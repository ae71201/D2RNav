float2 isometric(float2 d) {
    return float2(d.x - d.y, .5 * (d.x + d.y));
}

// One subtile is two world units. NDC to screen contributes another factor
// of 1/2, with Y down. Use the orthographic XZ columns, without translation.
void axes(float2 size,out float2 dx,out float2 dz){
    float2 ndc=size*float2(1,-1);
    dx=camera[21].xy*ndc; dz=camera[23].xy*ndc;
    // Keep the default isometric view when the transform is unavailable.
    float unit=size.y*(28.8/1080.);
    if(!(dx.x>.25*unit&&dx.x<6*unit&&dx.y>.1*unit&&dx.y<3*unit&&
         abs(dx.x+dz.x)<.05*unit&&abs(dx.y-dz.y)<.05*unit)){
        dx=unit*float2(1,.5);dz=unit*float2(-1,.5);
    }
}
