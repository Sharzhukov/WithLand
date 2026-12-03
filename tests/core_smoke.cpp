#include "core/Colony.hpp"
#include <iostream>

int main() {
    Colony colony("CI Colony");
    if (colony.GetName() != "CI Colony" || colony.GetPopulationCount() != 2 ||
        colony.GetAliveCount() != 2) {
        std::cerr << "A new colony must contain two living residents.\n";
        return 1;
    }

    auto& resident = colony.GetColonist(0);
    resident.UpdateDay();
    if (resident.GetDaysLived() != 1 || resident.GetHunger() != 98 ||
        resident.GetHealth() != 100 || resident.GetMood() != 100) {
        std::cerr << "The daily update or upper limits changed.\n";
        return 1;
    }

    resident.takeDamage(200);
    if (resident.GetHealth() != 0 || resident.GetAliveStatus()) {
        std::cerr << "Damage above current health must saturate at zero.\n";
        return 1;
    }

    return 0;
}
