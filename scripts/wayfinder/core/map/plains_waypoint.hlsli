// Cold Plains uses the first interior room adjoining the Blood Moor gate.
// The road affects the object's placement inside that room. Aim between
// the possible offsets (9..34) until the actual station is observed.
void plainsWaypoint(int2 gate){
 int2 room=clamp(gate/40,int2(1,1),span/40-2);
 estimateWaypoint(room*40+21);
}
