/*
 * Copyright (C) 2022 Open Source Robotics Foundation
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 *
*/

// We'll use a string and the gzmsg command below for a brief example.
// Remove these includes if your plugin doesn't need them.
#include <string>
#include <gz/common/Console.hh>

// This header is required to register plugins. It's good practice to place it
// in the cc file, like it's done here.
#include <gz/plugin/Register.hh>
#include <gz/sim/Model.hh>
#include <gz/sim/World.hh>
#include <gz/sim/components/World.hh>
#include <gz/sim/components/Link.hh>
#include <gz/sim/components/Model.hh>
#include <gz/sim/components/Name.hh>
#include <gz/sim/components/Collision.hh>
#include <ignition/gazebo/Link.hh>
#include <ignition/gazebo/World.hh>
#include <ignition/gazebo/components/ParentEntity.hh>
#include <gz/sim/components/ContactSensorData.hh>

// Don't forget to include the plugin's header.
#include "orpheus_charging_station/BasicSystem.hh"

// This is required to register the plugin. Make sure the interfaces match
// what's in the header.
IGNITION_ADD_PLUGIN(
    orpheus_charging_station::BasicSystem,
    gz::sim::System,
    orpheus_charging_station::BasicSystem::ISystemPostUpdate)

namespace orpheus_charging_station 
{

void BasicSystem::PostUpdate(const gz::sim::UpdateInfo &_info,
                             const gz::sim::EntityComponentManager &_ecm)
{
  if (!_info.paused && _info.iterations % 1000 == 0)
  {
    igndbg << "orpheus_charging_station::BasicSystem::PostUpdate" << std::endl;
    std::cout << "Entity Count: " << _ecm.EntityCount() << std::endl;
    // std::cout << "Entities: " << _ecm.Entities() << std::endl;
    // Get the world entity and then get model named 'orpheus'
    auto worldEntity = _ecm.EntityByComponents(gz::sim::components::World());
    auto modelEntity = _ecm.EntityByComponents(
        gz::sim::components::Model(),
        gz::sim::components::Name("orpheus"));
    // print the model name
    if (modelEntity)
    {
      auto modelName = _ecm.Component<gz::sim::components::Name>(modelEntity);
      std::cout << "Model Name: " << modelName->Data() << std::endl;
    }
    // get current which links are currently colliding with other models and print them
    auto links = _ecm.ChildrenByComponents(
        modelEntity,
        gz::sim::components::Link());
    for (const auto &link : links)
    {
      auto linkName = _ecm.Component<gz::sim::components::Name>(link);
      std::cout << "Link Name: " << linkName->Data() << std::endl;
      auto collisions = _ecm.ChildrenByComponents(
          link,
          gz::sim::components::Collision());
      for (const auto &collision : collisions)
      {
        auto collisionName = _ecm.Component<gz::sim::components::Name>(collision);
        std::cout << "Collision Name: " << collisionName->Data() << std::endl;
        auto contactSensorData = _ecm.Component<gz::sim::components::ContactSensorData>(collision);
        if (contactSensorData)
        {
          std::cout << "Contact Sensor Data: " << contactSensorData->Data() << std::endl;
        }
      }  
    }
  }
}

}  // namespace orpheus_charging_station