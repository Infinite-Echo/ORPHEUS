import rclpy 
from rclpy.node import Node
from smbus2 import SMBus
import numpy as np
from sensor_msgs.msg import BatteryState
from serial import Serial

class BatteryMonitor():
    INA219_ADDRESS          = 0x41
    INA219_REG_CONFIG       = 0x00
    INA219_REG_SHUNTVOLTAGE = 0x01
    INA219_REG_BUSVOLTAGE   = 0x02
    INA219_REG_POWER        = 0x03
    INA219_REG_CURRENT      = 0x04
    INA219_REG_CALIBRATION  = 0x05

    def __init__(self, node: Node, uart: Serial):
        self.node = node
        self.i2c = SMBus(1)
        self.battery_timer = self.node.create_timer(1.0, self.battery_cb)

    def battery_cb(self):
        self.battery_msg.voltage = self.get_bus_voltage()
        self.battery_msg.current = -(self.get_current()/1000)
        self.calculate_battery_percentage()

    def calculate_battery_percentage(self):
        charge = self.battery_msg.charge + (self.battery_msg.current/20.0) * (1/3600)
        self.battery_msg.charge = charge
        self.battery_msg.percentage = self.battery_msg.charge / 20.0

    def init_battery_monitor(self):
        #setup i2c comms
        self.i2c.read_i2c_block_data(self.INA219_ADDRESS, self.INA219_REG_CONFIG, 2)
        self.set_calibration(0x2000, 1, 1)

        self.battery_msg = BatteryState()
        self.battery_msg.power_supply_technology = BatteryState.POWER_SUPPLY_TECHNOLOGY_LIFE
        self.battery_msg.power_supply_health = BatteryState.POWER_SUPPLY_HEALTH_UNKNOWN
        self.battery_msg.power_supply_status = BatteryState.POWER_SUPPLY_STATUS_UNKNOWN
        self.battery_msg.capacity = 20.0
        self.battery_msg.design_capacity = 20.0
        self.battery_msg.header.frame_id = 'base_link'
        self.battery_msg.header.stamp = self.node.get_clock().now().to_msg()

    def get_bus_voltage(self):
        bus_voltage = self.i2c.read_block_data(self.INA219_ADDRESS, self.INA219_REG_BUSVOLTAGE, 2)
        return bus_voltage * 0.001

    def get_shunt_voltage(self):
        shunt_voltage = self.i2c.read_block_data(self.INA219_ADDRESS, self.INA219_REG_SHUNTVOLTAGE, 2)
        return shunt_voltage * 0.01

    def get_current(self):
        current = self.i2c.read_block_data(self.INA219_ADDRESS, self.INA219_REG_CURRENT, 2)
        return current / self.current_divider_mA

    def get_power(self):
        power = self.i2c.read_block_data(self.INA219_ADDRESS, self.INA219_REG_POWER, 2)
        return power * self.power_multiplier_mW

    def set_calibration(self, calibration_value: np.uint16, current_divider_mA, power_multiplier_mW):
        self.current_divider_mA = current_divider_mA
        self.power_multiplier_mW = power_multiplier_mW
        self.i2c.write_block_data(self.INA219_ADDRESS, self.INA219_REG_CALIBRATION, calibration_value)