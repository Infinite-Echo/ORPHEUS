import rclpy.callback_groups
from rclpy.node import Node
import rclpy
from rclpy.parameter import Parameter
from rcl_interfaces.msg import Parameter as ParameterMsg
from geometry_msgs.msg import PoseStamped
import yaml
from rclpy.impl.rcutils_logger import RcutilsLogger
from geometry_msgs.msg import Pose2D, PoseWithCovarianceStamped, PoseWithCovariance
from transforms3d.euler import quat2euler
from rcl_interfaces.srv import SetParameters
from std_srvs.srv import Empty as EmptySrv
from slam_toolbox.srv import DeserializePoseGraph

import os
from ament_index_python.packages import get_package_share_directory

class Station():
    def __init__(self, station_name: str = 'station 1', station_id: int = 1, pose: list = [], orientation: list = []):
        self.pose_stamped = PoseStamped()
        self.pose_stamped.header.frame_id = 'map'
        self.station_name = station_name
        self.station_id = station_id
        self.pose_stamped.pose.position.x = pose[0]
        self.pose_stamped.pose.position.y = pose[1]
        self.pose_stamped.pose.orientation.x = orientation[0]
        self.pose_stamped.pose.orientation.y = orientation[1]
        self.pose_stamped.pose.orientation.z = orientation[2]
        self.pose_stamped.pose.orientation.w = orientation[3]

    def get_pose(self, node: Node) -> PoseStamped:
        self.pose_stamped.header.stamp = node.get_clock().now().to_msg()
        return self.pose_stamped
    
    def get_2d_coords(self):
        return [self.pose_stamped.pose.position.x, self.pose_stamped.pose.position.y]

    def set_header_time(self, time):
        self.pose_stamped.header.stamp = time
    
    def to_yaml(self) -> dict:
        station_data = {
            'name': self.station_name,
            'id': self.station_id,
            'global_pose': [round(self.pose_stamped.pose.position.x, 6),
                            round(self.pose_stamped.pose.position.y, 6),
                            round(self.pose_stamped.pose.position.z, 6)],
            'global_orientation': [
                            round(self.pose_stamped.pose.orientation.x, 6),
                            round(self.pose_stamped.pose.orientation.y, 6),
                            round(self.pose_stamped.pose.orientation.z, 6),
                            round(self.pose_stamped.pose.orientation.w, 6),],
        }
        return station_data

class StationManager():
    def __init__(self, node: Node):
        self.node = node
        self.stations = {}
        self.init_params()
        self.station_cb_group = rclpy.callback_groups.MutuallyExclusiveCallbackGroup()
        self.grid_localizer_map_client = self.node.create_client(SetParameters, '/occupancy_grid_localizer/set_parameters', 
                                                        callback_group=self.station_cb_group)
        self.grid_search_client = self.node.create_client(EmptySrv, '/trigger_grid_search_localization', 
                                                        callback_group=self.station_cb_group)
        self.slam_map_client = self.node.create_client(DeserializePoseGraph, '/slam_toolbox/deserialize_map', 
                                                        callback_group=self.station_cb_group)
        self.localize_sub = self.node.create_subscription(PoseWithCovarianceStamped, '/localization_result', self.localize_cb, 
                                                                10, callback_group=self.station_cb_group)

    def init_params(self):
        self.node.declare_parameter('map_dir', os.path.join(get_package_share_directory('orpheus_bringup'), 'map'))
        self.node.declare_parameter('station_database_name', '')
        self.node.declare_parameter('map_name', 'empty')
        self.map_dir = self.node.get_parameter('map_dir').get_parameter_value().string_value
        self.station_database_name = self.node.get_parameter('station_database_name').get_parameter_value().string_value
        self.map_name = self.node.get_parameter('map_name').get_parameter_value().string_value
        self.set_stations_from_file()

    def get_stations(self):
        return self.stations
    
    def set_stations_database_name(self, station_database_name):
        self.station_database_name = station_database_name

    def load_map(self):
        map_file = self.get_map_file()
        if self.grid_localizer_map_client.service_is_ready():
            with open(self.get_map_file() + '.yaml', 'r') as f:
                map_data = yaml.load(f, Loader=yaml.FullLoader)
                req = SetParameters.Request()
                req.parameters = [
                    Parameter('map_yaml_path', Parameter.Type.STRING, map_file + '.yaml').to_parameter_msg(),
                    Parameter('image', Parameter.Type.STRING, map_file + '.png').to_parameter_msg(),
                    Parameter('origin', Parameter.Type.DOUBLE_ARRAY, [
                        float(map_data['origin'][0]),
                        float(map_data['origin'][1]),
                        float(map_data['origin'][2]),
                    ]).to_parameter_msg()
                ]
                self.grid_localizer_map_client.call_async(req)

    def get_map_file(self) -> str:
        '''
        Returns the path to the map file but without an extension (aka .png, .yaml, etc)
        '''
        filename = self.get_map_name()
        filepath = self.get_map_dir()
        return os.path.join(filepath, filename, filename)
    
    def get_map_dir(self):
        return self.map_dir

    def get_map_name(self):
        return self.map_name
    
    def get_map_list(self):
        map_list = []
        for entry in os.scandir(self.get_map_dir()):
            if entry.is_dir():
                if self.check_dir_for_map_files(entry.name, entry.path):
                    map_list.append(entry.name)
        return map_list
    
    def check_dir_for_map_files(self, map_name: str, path: str):
        if not os.path.exists(os.path.join(path, f'{map_name}.yaml')):
            return False
        elif not os.path.exists(os.path.join(path, f'{map_name}.png')):
            return False
        elif not os.path.exists(os.path.join(path, f'{map_name}.posegraph')):
            return False
        elif not os.path.exists(os.path.join(path, f'{map_name}.data')):
            return False
        else:
            return True
        
    def get_station_file_list_for_map(self, map_name: str):
        station_files = []
        for entry in os.scandir(os.path.join(self.get_map_dir(), map_name, 'stations')):
            if entry.name.endswith('.yaml'):
                station_files.append(entry.name.removesuffix('.yaml'))
        self.node.get_logger().info(f'Stations: {station_files}')
        return station_files
    
    def get_station_coords(self, station_file_name):
        self.set_station_database_name(station_file_name)
        self.set_stations_from_file()
        station_coords = []
        for i in range(0, 5):
            coords = self.get_station_2d_coords_from_id(i)
            if coords != False:
                station_coords.append(coords)
        if len(station_coords) <= 0:
            self.node.get_logger().warn(f'No Stations Present in Selected Database "{station_file_name}"')
        return station_coords
    
    def set_map_params(self, map_name: str, map_dir: str):
        self.map_name = map_name
        self.map_dir = map_dir

    def change_map(self, map_name: str):
        self.map_name = map_name

    def set_stations_from_file(self):
        self.clear_stations()
        station_file = self.get_station_database_file()
        if station_file != '':
            try:
                with open(station_file, 'r') as file:
                    stations_yaml = yaml.load(file, Loader=yaml.FullLoader)
                    stations = stations_yaml['Stations']
                    # if stations_yaml['Map'] != '':
                    #     self.set_map_params(stations_yaml['Map'], self.node.get_parameter('map_dir').get_parameter_value().string_value)
                    for station in stations:
                        self.stations[station['id']] = Station(station['name'], station['id'], 
                                                                station['global_pose'], station['global_orientation'])
            except FileNotFoundError:
                self.node.get_logger().warn(f'Unable to open file: "{station_file}". Does it exist?')
            except PermissionError:
                self.node.get_logger().warn(f'Unable to open file: "{station_file}". Insufficient permissions.')
            except: 
                self.node.get_logger().error(f'Unable to get stations from file: "{station_file}". Unknown Error.')
            
    def clear_stations(self):
        self.stations.clear()

    def get_station_database_file(self) -> str:
        '''
        Returns the full path to the station database file
        '''
        filename = self.get_station_database_name()
        filepath = self.get_map_dir()
        map_name = self.get_map_name()
        value = os.path.join(filepath, map_name, 'stations', f'{filename}.yaml')
        return value
    
    def get_station_database_name(self) -> str:
        return self.station_database_name
    
    def set_station_database_name(self, station_database_name):
        self.station_database_name = station_database_name

    def create_station_at_pose(self, pose: PoseWithCovarianceStamped, station_name: str = None, station_id: int = 1):
        if station_name == None:
            station_name = f'Station {station_id}'
        new_station = Station(station_name=station_name,
                              station_id=station_id, 
                              pose=[pose.pose.pose.position.x, pose.pose.pose.position.y, pose.pose.pose.position.z],
                              orientation=[pose.pose.pose.orientation.x,
                                           pose.pose.pose.orientation.y,
                                           pose.pose.pose.orientation.z,
                                           pose.pose.pose.orientation.w,])
        if station_id in self.stations:
            self.node.get_logger().warn(f'Overwriting the Existing Station ID "{station_id}" in Database.')
        self.stations[station_id] = new_station

    def write_stations_to_file(self, filename: str = ''):
        if filename == '':
            file = self.get_station_database_file()
        else: 
            file = os.path.join(self.get_map_dir(), self.get_map_name(), 'stations', filename)
        station_list = []
        stations = self.get_stations()
        # self.node.get_logger().info(f'Stations: {self.get_stations()}')
        for station in stations.values():
            station_list.append(station.to_yaml())
        station_yaml = {'Stations': station_list}
        try:
            with open(file, 'w') as f:
                yaml.dump(station_yaml, f)
                self.node.get_logger().info(f'Wrote Stations to {file}')
        except PermissionError:
            self.node.get_logger().warn(f'Unable to write to file: "{file}". Insufficient permissions.')
        except Exception as err:
            self.node.get_logger().warn(f'Failed to Write File: Unexpected {err=}, {type(err)=}')
        # except: 
        #     self.node.get_logger().error(f'Unable to write to file: "{file}". Unknown Error.')
        
    def get_station_pose_from_id(self, station_id: int = 0):
        station = self.get_station_from_id(station_id=station_id)
        if station != False:
            return self.stations[station_id].get_pose(self.node)
        else:
            return False
        
    def get_station_2d_coords_from_id(self, station_id: int = 0):
        station = self.get_station_from_id(station_id=station_id)
        if station != False:
            return self.stations[station_id].get_2d_coords()
        else:
            return False
        
    def get_station_from_id(self, station_id: int = 0):
        if station_id in self.stations:
            return self.stations[station_id]
        else:
            return False
        
    def localize(self):
        if self.grid_search_client.service_is_ready():
            self.node.get_logger().info(f'Attempting Automatic Localization...')
            self.grid_search_client.call_async(EmptySrv.Request())
        else:
            self.node.get_logger().warn(f'Localize Service Unavailable. \
                                   Please Wait to Try Again or Check if it is Active.')
            
    def localize_cb(self, msg: PoseWithCovarianceStamped):
        load_map_req = DeserializePoseGraph.Request()
        load_map_req.filename = self.get_map_file()
        load_map_req.match_type = DeserializePoseGraph.Request.START_AT_GIVEN_POSE
        load_map_req.initial_pose.x = msg.pose.pose.position.x
        load_map_req.initial_pose.y = msg.pose.pose.position.y
        rpy = quat2euler([
            msg.pose.pose.orientation.w,
            msg.pose.pose.orientation.x,
            msg.pose.pose.orientation.y,
            msg.pose.pose.orientation.z,
        ], 'sxyz')
        load_map_req.initial_pose.theta = rpy[2]
        if self.slam_map_client.service_is_ready():
            self.node.get_logger().info(f'Attempting Automatic Localization...')
            self.slam_map_client.call_async(load_map_req)
        else:
            self.node.get_logger().warn(f'DeserializePoseGraph Service Unavailable. \
                                   Please Wait to Try Again or Check if it is Active.')