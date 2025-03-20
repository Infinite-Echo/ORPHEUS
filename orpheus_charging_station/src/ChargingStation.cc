#include <gz/common/Plugin.hh>
#include <gz/physics.hh>
#include <gz/transport.hh>
#include <gz/msgs.hh>
#include <sdf/sdf.hh>

namespace gazebo
{
  class ChargingStationPlugin : public WorldPlugin
  {
  public:
    void Load(physics::WorldPtr _world, sdf::ElementPtr _sdf) override
    {
      this->world = _world;
      this->node = transport::NodePtr(new transport::Node());
      this->node->Init(this->world->Name());
      this->battery_pub = this->ros_node->create_publisher<sensor_msgs::msg::BatteryState>("/battery_state", 10);

      this->contactSub = this->node->Subscribe("~/physics/contacts", &ChargingStationPlugin::OnContact, this);
      
      // Spawn charging station
      sdf::SDF chargingSDF;
      chargingSDF.SetFromString(R"(<sdf version='1.6'><model name='charging_station'><include><uri>model://charging_station</uri></include></model></sdf>)");
      _world->InsertModelSDF(chargingSDF);
      RCLCPP_INFO(this->ros_node->get_logger(), "Charging station spawned");
    }

  private:
    void OnContact(ConstContactsPtr &_msg)
    {
      for (int i = 0; i < _msg->contact_size(); ++i)
      {
        std::string collision1 = _msg->contact(i).collision1();
        std::string collision2 = _msg->contact(i).collision2();

        if ((collision1.find("charging_station") != std::string::npos && collision2.find("charging_contacts") != std::string::npos) ||
            (collision2.find("charging_station") != std::string::npos && collision1.find("charging_contacts") != std::string::npos))
        {
          DETAIL_IGNITION_MSGS_VISIBLE_H
          battery_msg.percentage = 1.0;
          battery_msg.power_supply_status = sensor_msgs::msg::BatteryState::POWER_SUPPLY_STATUS_CHARGING;
          this->battery_pub->publish(battery_msg);
          RCLCPP_INFO(this->ros_node->get_logger(), "Robot is charging");
          break;
        }
      }
    }

    physics::WorldPtr world;
    transport::NodePtr node;
    transport::SubscriberPtr contactSub;
    rclcpp::Node::SharedPtr ros_node;
    rclcpp::Publisher<sensor_msgs::msg::BatteryState>::SharedPtr battery_pub;
  };

  GZ_REGISTER_WORLD_PLUGIN(ChargingStationPlugin)
}
