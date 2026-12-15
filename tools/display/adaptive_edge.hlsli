// Rows are at least 27 pixels apart. A marker's 20px sampling box and
// a 12px plate half-height can obstruct up to three rows. Encode the
// inclusive interval once, instead of scanning every row for every label.
uint obstructed(float y,float first,float pitch,float radius) {
    uint a=uint(clamp(ceil((y-first-radius)/pitch),0.,31.));
    uint b=uint(clamp(1.+floor((y-first+radius)/pitch),0.,31.));
    return (1u<<b)-(1u<<a);
}

float4 edgeCaptions(float2 px,float2 limit,float2 translation,float2 shift,
                    float scale,uint n,float2 marks[WF_CAPACITY],uint ids[WF_CAPACITY]) {
    // Normally align end rows to the top and bottom arrows. If the frame
    // is short, allow two extra rows in gaps beside those arrows.
    bool tight=limit.y<200.;
    float top=(tight?13.5:34.)-limit.y;
    uint rows=uint(clamp(1.+floor(-2.*top/27.),2.,30.));
    float pitch=-2.*top/float(rows-1);
    if(abs(px.y)>13.-top || abs(frac((px.y-top)/pitch+.5)-.5)*pitch>13.)return 0;
    uint allRows=(1u<<rows)-1u;
    uint player=obstructed(-shift.y,top,pitch,25.);
    uint obstacles[WF_CAPACITY],occupied[WF_CAPACITY];
    float2 plates[WF_CAPACITY]; // x centre and actual half width
    [unroll] for(uint j=0;j<WF_CAPACITY;++j){
        // A near pin reaches <11px, even at maximum stroke and size.
        // Use its smaller guard to preserve room in crowded interiors.
        obstacles[j]=obstructed(marks[j].y,top,pitch,ids[j]>=512?24.:33.);
        occupied[j]=0;
        plates[j]=0;
    }
    [loop] for(uint i=0;i<n;++i){
        uint id=ids[i]&255;
        float natural=max(12.,ceil(.5*labelWidth(id))+6.);
        float2 bearing=marks[i]+translation;
        float side=marks[i].x<0.?-1.:1.;
        // Leave space for two columns when a narrow frame cannot fit
        // one row per label plus the player and edge arrows.
        float inner=limit.x-22.;
        float pairWidth=.5*inner-2.;
        float halfW=min(natural,rows<=n+(tight?4:2)?pairWidth:inner);
        float2 span=float2(halfW+22.,34.);
        float2 anchor=marks[i]-bearing/max(.001,max(abs(bearing.x)/span.x,abs(bearing.y)/span.y));
        // A diagonal ray clipped by a side can point into its own label.
        // Keep the near edge clear so the closest row stays available.
        if(tight && abs(marks[i].x)>=limit.x-1.)
            anchor=float2(side*(inner-halfW),marks[i].y);
        uint pivot=uint(clamp(round((anchor.y-top)/pitch),0.,float(rows-1)));
        float x=clamp(anchor.x,-(limit.x-halfW-2.),limit.x-halfW-2.);
        // Normally the first candidate has a free row. In crowded 4:3
        // views try the nearer side, the opposite side, then narrow lanes.
        [loop] for(uint trial=0;trial<13;++trial){
            if(trial>0){
                halfW=min(natural,trial<3?pairWidth:inner/(trial<6?3.:5.)-2.);
                float lane=trial<6?(trial==5?0.:(trial&1?side:-side)):side*(4.-.5*trial);
                x=trial<11?lane*(inner-halfW):(trial==11?side:-side)*(limit.x-halfW-2.);
            }
            uint blocked=abs(x+shift.x)<halfW+13.?player:0;
            [loop] for(uint j=0;j<n;++j){
                if(abs(x-marks[j].x)<halfW+(ids[j]>=512?12.:21.))blocked|=obstacles[j];
                if(abs(x-plates[j].x)<halfW+plates[j].y+4.)blocked|=occupied[j];
            }
            uint freeRows=allRows&~blocked;
            if(!freeRows)continue;
            uint up=firstbithigh(freeRows&((2u<<pivot)-1u));
            uint down=firstbitlow(freeRows&(~0u<<pivot));
            uint row=up<rows && (down>=rows || pivot-up<=down-pivot)?up:down;
            occupied[i]=1u<<row;
            plates[i]=float2(x,halfW);
            float2 delta=px-float2(x,top+pitch*float(row));
            [branch] if(all(abs(delta)<float2(halfW+1.,13.)))
                return centreLabel(delta,id,tintFor(id,(ids[i]&256)!=0),scale,halfW);
            break;
        }
    }
    return 0;
}
