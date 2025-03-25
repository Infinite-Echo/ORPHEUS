import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from fastapi import FastAPI, WebSocket
from fastapi.responses import HTMLResponse
import uvicorn
import threading

# ROS2 Node Class
class WebServerNode(Node):
    def __init__(self):
        super().__init__('web_server')
        self.publisher = self.create_publisher(String, 'web_commands', 10)

    def publish_command(self, msg):
        ros_msg = String()
        ros_msg.data = msg
        self.publisher.publish(ros_msg)

# FastAPI app
app = FastAPI()

# HTML page (basic UI)
@app.get("/")
def read_root():
    html_content = """
    <html>
    <head>
        <title>ROS2 Web Server</title>
        <script>
            let ws = new WebSocket("ws://" + window.location.host + "/ws");
            function sendCommand(command) {
                ws.send(command);
            }
        </script>
    </head>
    <body>
        <h1>ROS2 Web Server</h1>
        <button onclick="sendCommand('start')">Start</button>
        <button onclick="sendCommand('stop')">Stop</button>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content, status_code=200)

# WebSocket communication
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    node = app.state.node

    try:
        while True:
            data = await websocket.receive_text()
            node.get_logger().info(f"Received command: {data}")
            node.publish_command(data)
    except Exception as e:
        node.get_logger().warn(f"WebSocket error: {e}")
    finally:
        await websocket.close()

# Run the web server in a separate thread
def start_server(node):
    app.state.node = node
    uvicorn.run(app, host="0.0.0.0", port=8000)

def main():
    rclpy.init()
    node = WebServerNode()

    # Start the web server in a separate thread
    server_thread = threading.Thread(target=start_server, args=(node,), daemon=True)
    server_thread.start()

    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
