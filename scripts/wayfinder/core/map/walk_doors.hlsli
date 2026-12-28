// Offsets along a shared maze edge in subtiles. Opposite travel directions
// must use the same opening. Keep the room midpoint for other families.
int walkMazeTangent(uint level,int2 from,int2 to,int fallback){
 // Catacomb openings 11..29 and 31..49 exclude the midpoint at 30.
 if(level-34u<3u)return 20;
 // Sewer rooms have asymmetric doors. Palace rooms only open at 21..24.
 if(level-47u<3u||level==65u)return from.x!=to.x?32:22;
 if(level-62u<3u)return 22;
 // The ice caves share the first opening at 21..33 on both axes.
 if(level==113u||level==115u||level==118u)return 27;
 return fallback;
}
