import rclpy 
from rclpy.node import Node
from smbus2 import SMBus
import numpy as np
from sensor_msgs.msg import BatteryState
from serial import Serial
import struct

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

    def __init__(self, node: Node, uart: Serial):
        self.node = node
        self.i2c = SMBus(7)
        self.init_battery_monitor()
        self.battery_timer = self.node.create_timer(1.0, self.battery_cb)

    def battery_cb(self):
        self.battery_msg.voltage = self.get_bus_voltage()
        self.node.get_logger().info(f'Battery Voltage: {self.battery_msg.voltage}V')
        self.battery_msg.current = self.get_current()
        self.node.get_logger().info(f'Current: {self.battery_msg.current}A')

        # self.calculate_battery_percentage()

    def calculate_battery_percentage(self):
        charge = self.battery_msg.charge + (self.battery_msg.current/20.0) * (1/3600)
        self.battery_msg.charge = charge
        self.battery_msg.percentage = self.battery_msg.charge / 20.0

    def init_battery_monitor(self):
        #setup i2c comms
        self.i2c.read_word_data(self.INA260_ADDRESS, self.INA260_REG_CONFIG)
        die_id = self.i2c.read_word_data(self.INA260_ADDRESS, self.INA260_REG_DIE_ID)
        man_id = self.i2c.read_word_data(self.INA260_ADDRESS, self.INA260_REG_MAN_ID)
        self.node.get_logger().info(f'die_id: {struct.pack("<H", die_id).hex()}')
        self.node.get_logger().info(f'man_id: {man_id}')

        self.battery_msg = BatteryState()
        self.battery_msg.power_supply_technology = BatteryState.POWER_SUPPLY_TECHNOLOGY_LIFE
        self.battery_msg.power_supply_health = BatteryState.POWER_SUPPLY_HEALTH_UNKNOWN
        self.battery_msg.power_supply_status = BatteryState.POWER_SUPPLY_STATUS_UNKNOWN
        self.battery_msg.capacity = 20.0
        self.battery_msg.design_capacity = 20.0
        self.battery_msg.header.frame_id = 'base_link'
        self.battery_msg.header.stamp = self.node.get_clock().now().to_msg()

        self.battery_cb()

    def get_bus_voltage(self):
        bus_voltage = self.i2c.read_word_data(self.INA260_ADDRESS, self.INA260_REG_BUSVOLTAGE)
        bus_voltage = int.from_bytes(bus_voltage.to_bytes(2, 'little'), 'big')
        return float(bus_voltage * self.INA260_VOLTAGE_LSB)/1000

    def get_current(self):
        current = self.i2c.read_i2c_block_data(self.INA260_ADDRESS, self.INA260_REG_CURRENT, 2)
        current = struct.unpack('>h', bytes(current))[0]
        return float(current * self.INA260_CURRENT_LSB)

    def get_power(self):
        power = self.i2c.read_word_data(self.INA260_ADDRESS, self.INA260_REG_POWER)
        power = struct.unpack('>H', struct.pack("<H", power))
        return power * self.INA260_POWER_LSB