from serial import Serial
from rclpy.logging import get_logger

def uart_send(uart: Serial, msg: bytes):
    uart.write(msg)
    uart.flush()

def uart_send_batt(uart: Serial, percentage):
    msg = b'BATT' + bytes([int(percentage*100)]) + b'\r'
    uart_send(uart, msg)
    
def uart_send_rgb(uart: Serial, LED_num: int, LED_mode: int, red: int, green: int, blue: int):
    msg = b'RGB' + bytes([LED_num, LED_mode, red, green, blue]) + b'\r'
    uart_send(uart, msg)

def uart_send_buzz(uart: Serial, mode: int, val: int):
    msg = b'BUZZ' + bytes([mode, val]) + b'\r'
    uart_send(uart, msg)

def uart_send_ip(uart: Serial, ip: str):
    msg = b'IP' + bytes(ip, 'ascii') + b'\r'
    uart_send(uart, msg)

def uart_send_status(uart: Serial, status: str):
    msg = b'STATUS' + bytes(status, 'ascii') + b'\r'
    uart_send(uart, msg)

def uart_send_time(uart: Serial, time: int):
    msg = b'TIME' + bytes([time]) + b'\r'
    uart_send(uart, msg)

def uart_send_wifi(uart: Serial, wifi: int):
    msg = b'WIFI' + bytes([wifi]) + b'\r'
    uart_send(uart, msg)

def uart_send_error(uart: Serial, error: int):
    msg = b'ERROR' + bytes([error]) + b'\r'
    uart_send(uart, msg)