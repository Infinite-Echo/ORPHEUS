import rclpy 
from rclpy.node import Node
from smbus2 import SMBus
import numpy as np
from sensor_msgs.msg import BatteryState
from serial import Serial
import struct
from orpheus_commander.uart_utils import *
from flask_socketio import SocketIO, emit

class BatteryMonitor():
    INA260_ADDRESS          = 0x41
    INA260_REG_CONFIG       = 0x00
    INA260_REG_CURRENT      = 0x01
    INA260_REG_BUSVOLTAGE   = 0x02
    INA260_REG_POWER        = 0x03
    INA260_REG_MAN_ID       = 0xFE
    INA260_REG_DIE_ID       = 0xFF
    
    INA260_CURRENT_LSB      = 1.25 #mA
    INA260_VOLTAGE_LSB      = 1.25 #mV
    INA260_POWER_LSB        = 10 #mW

    def __init__(self, node: Node, uart: Serial, socketio: SocketIO):
        self.node = node
        self.uart = uart
        self.socketio = socketio
        self.i2c = SMBus(7)
        self.last_percentage_sent = 0.0
        self.batt_pub = self.node.create_publisher(BatteryState, '/battery_state', 10)
        self.init_battery_monitor()
        self.battery_timer = self.node.create_timer(1.0, self.battery_cb)
        self.is_docked = False

    def emit_battery_percentage(self):
        self.socketio.emit('battery', {'percentage': int(self.last_percentage_sent * 100)})

    def battery_cb(self):
        self.battery_msg.voltage = self.get_bus_voltage()
        self.node.get_logger().debug(f'Battery Voltage: {self.battery_msg.voltage}V')
        self.battery_msg.current = self.get_current()
        self.node.get_logger().debug(f'Current: {self.battery_msg.current}A')
        self.calculate_battery_percentage()
        self.battery_msg.power_supply_status = self.get_battery_status()
        self.battery_msg.header.stamp = self.node.get_clock().now().to_msg()
        self.batt_pub.publish(self.battery_msg)
        if abs(self.battery_msg.percentage - self.last_percentage_sent) >= 0.01:
            self.last_percentage_sent = round(self.battery_msg.percentage, 2)
            self.emit_battery_percentage()
            uart_send_batt(self.uart, self.last_percentage_sent)

    def get_battery_status(self):
        if self.battery_msg.percentage >= 1.0 and self.battery_msg.voltage >= 13.6:
            return BatteryState.POWER_SUPPLY_STATUS_FULL
        elif self.battery_msg.current > 0.0:
            self.is_docked = True
            return BatteryState.POWER_SUPPLY_STATUS_CHARGING
        elif self.battery_msg.current < 0.0:
            self.is_docked = False
            return BatteryState.POWER_SUPPLY_STATUS_DISCHARGING
        elif self.battery_msg.current == 0.0:
            return BatteryState.POWER_SUPPLY_STATUS_NOT_CHARGING #Probably will never be this status
        else:
            return BatteryState.POWER_SUPPLY_STATUS_UNKNOWN #Should never be this status

    def calculate_battery_percentage(self):
        self.node.get_logger().debug(f'charge: {self.battery_msg.charge}')
        self.node.get_logger().debug(f'Percentage: {self.battery_msg.percentage}')
        charge = self.battery_msg.charge + ((self.battery_msg.current/50.0) * (1/3600))
        self.battery_msg.charge = charge
        self.battery_msg.percentage = self.battery_msg.charge / 50.0
        if self.battery_msg.percentage > 1.0:
            self.battery_msg.percentage = 1.0

    def init_battery_monitor(self):
        #setup i2c comms
        self.i2c.read_word_data(self.INA260_ADDRESS, self.INA260_REG_CONFIG)
        die_id = self.i2c.read_word_data(self.INA260_ADDRESS, self.INA260_REG_DIE_ID)
        man_id = self.i2c.read_word_data(self.INA260_ADDRESS, self.INA260_REG_MAN_ID)
        self.node.get_logger().debug(f'die_id: {struct.pack("<H", die_id).hex()}')
        self.node.get_logger().debug(f'man_id: {man_id}')

        self.battery_msg = BatteryState()
        self.battery_msg.power_supply_technology = BatteryState.POWER_SUPPLY_TECHNOLOGY_LIFE
        self.battery_msg.power_supply_health = BatteryState.POWER_SUPPLY_HEALTH_UNKNOWN
        self.battery_msg.power_supply_status = BatteryState.POWER_SUPPLY_STATUS_UNKNOWN
        self.battery_msg.capacity = 50.0
        self.battery_msg.design_capacity = 50.0
        self.battery_msg.percentage = self.estimate_SoC_from_voltage(self.get_bus_voltage())
        self.battery_msg.charge = 50.0 * self.battery_msg.percentage
        self.battery_msg.header.frame_id = 'base_link'
        self.battery_msg.header.stamp = self.node.get_clock().now().to_msg()

        self.battery_cb()

    def get_bus_voltage(self):
        bus_voltage = self.i2c.read_i2c_block_data(self.INA260_ADDRESS, self.INA260_REG_BUSVOLTAGE, 2)
        bus_voltage = struct.unpack('>H', bytes(bus_voltage))[0]
        return float(bus_voltage * self.INA260_VOLTAGE_LSB)/1000

    def get_current(self):
        current = self.i2c.read_i2c_block_data(self.INA260_ADDRESS, self.INA260_REG_CURRENT, 2)
        current = struct.unpack('>h', bytes(current))[0]
        return float(current * self.INA260_CURRENT_LSB)/1000

    def get_power(self):
        power = self.i2c.read_i2c_block_data(self.INA260_ADDRESS, self.INA260_REG_POWER, 2)
        power = struct.unpack('>H', bytes(power))[0]
        return power * self.INA260_POWER_LSB
    
    def estimate_SoC_from_voltage(self, voltage: float) -> float:
        if voltage >= 13.6:
            return 1.0
        elif voltage >= 13.4:
            return 0.9
        elif voltage >= 13.3:
            return 0.8
        elif voltage >= 13.2:
            return 0.7
        elif voltage >= 13.1:
            return 0.6
        elif voltage >= 13.0:
            return 0.5
        elif voltage >= 12.95:
            return 0.4
        elif voltage >= 12.9:
            return 0.3
        elif voltage >= 12.8:
            return 0.2
        elif voltage >= 12.0:
            return 0.1