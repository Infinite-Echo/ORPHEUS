from setuptools import find_packages, setup

package_name = 'orpheus_commander'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/templates', ['templates/index.html']),
        ('share/' + package_name + '/static', ['static/doorway_sim_apr17.png']),
        ('share/' + package_name + '/static', ['static/capstone_room_apr16.png']),
        ('share/' + package_name + '/static', ['static/overlay.png']),
        ('share/' + package_name + '/static', ['static/styles.css']),
        ('share/' + package_name + '/static', ['static/main.js']),
        ('share/' + package_name + '/launch/', ['launch/front_panel.launch.py']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='echo',
    maintainer_email='colin.fuelberth@icloud.com',
    description='TODO: Package description',
    license='TODO: License declaration',
    tests_require=['pytest'],
    py_modules=['orpheus_commander.battery_monitor',
                'orpheus_commander.station',
                'orpheus_commander.status',
                'orpheus_commander.uart_utils',
                'orpheus_commander.orpheus_navigator'],
    entry_points={
        'console_scripts': [
            'commander_node = orpheus_commander.commander_node:main',
            'front_panel_node = orpheus_commander.front_panel_node:main',
        ],
    },
)
