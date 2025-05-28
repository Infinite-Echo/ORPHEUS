import Jetson.GPIO as GPIO
import time

def test_cb(channel):
    print('HERE')
    print(f'Channel: {channel}')
    if GPIO.input(channel) == 0:
        print('LOW')
    else:
        print('HIGH')

# Pin Definitions
input_pin = 29

# Pin Setup
GPIO.setmode(GPIO.BOARD)  # BCM pin-numbering scheme
GPIO.setup(input_pin, GPIO.IN, GPIO.PUD_DOWN)
GPIO.add_event_detect(input_pin, GPIO.BOTH, callback=test_cb)

print("Press CTRL+C to exit")
try:
    while True:
        time.sleep(1)
        # print(GPIO.input(input_pin))
        # GPIO.output(output_pin, GPIO.LOW)
        # time.sleep(1)
except KeyboardInterrupt:
    print("Exiting program")
finally:
    GPIO.cleanup()