#include "sites.hlsli"
#include "snow_waypoint.hlsli"

// Resolve exactly one act. Geometry can select an area, never a different act.
void resolveArea(uint act){
 area=0;orig=0;span=0;
 if(act==1){initMaps();locateFirst();}else locateOther(act);
 pins=0;extraPins=0;approximate=0;mazeRequest=0;pending=0;
 loadRoomRows();
 if(act==1)identify();else otherActs(act);
 if((area>=2&&area<=7)||area==39||(area>=41&&area<=44)||
    (area==106&&!(riverPin.x&&inside(riverPin,orig,span))))solveField(act==1);
 if(mazeRequest)buildMaze(mazeRequest,act==1);
 if(area==112||area==117)snowWaypoint();
 if(!area)return;
 fixedTargets();
 if(stationArea(area)){
  if(stationAct==act&&inside(stationPos,orig,span))markWaypoint(stationPos-orig);
  if(waypoint)assignTarget(WAYPOINT_ID,unpack(waypoint-1),waypointEstimate);
 }
 resolveTargets();
}
