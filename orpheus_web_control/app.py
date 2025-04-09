from flask import Flask, render_template
from flask_socketio import SocketIO
import threading
from ros2_publisher import OrpheusWebServer
import rclpy

# Initialize ROS2 before creating any nodes
rclpy.init()

app = Flask(__name__)
socketio = SocketIO(app)
ros_pub = OrpheusWebServer()

@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('joystick')
def handle_joystick(data):
    linear = float(data.get('linear', 0))
    angular = float(data.get('angular', 0))
    ros_pub.publish_velocity(linear, angular)

@socketio.on('command')
def handle_command(data):
    ros_pub.publish_command(data['command'])

def battery_sim():
    import random
    import time
    while True:
        battery_level = random.randint(20, 100)
        socketio.emit('battery', {'level': battery_level})
        time.sleep(5)

# Background thread for battery updates
threading.Thread(target=battery_sim, daemon=True).start()

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=8000)
