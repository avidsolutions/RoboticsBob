// PicoSCARA. Units mm. Rev A. One support-free nominal part at a time.
part = "upper"; // [upper,forearm,foot,column,finger]
L1 = 120.0;
L2 = 100.0;
assert(L1 >= 110 && L1 <= 130 && L2 >= 90 && L2 <= 110);
$fn = 128;
module bore(x,y,d,h) { translate([x,y,-1]) cylinder(d=d,h=h+2); }
module group(h) { for(x=[-10,10], y=[-10,10]) bore(x,y,3.6,h); }
module link(p) {
  difference() {
    hull() { cylinder(d=40,h=10); translate([p,0,0]) cylinder(d=40,h=10); }
    group(10); translate([p,0,0]) group(10);
  }
}
if (part=="upper") link(L1);
else if (part=="forearm") link(L2);
else if (part=="foot") difference() {
    translate([-40,-40,0]) cube([80,80,8]);
    group(8);
    for(x=[-32,32], y=[-32,32]) bore(x,y,5.6,8);
}
else if (part=="column") difference() { cylinder(d=48,h=65); group(65); }
else if (part=="finger") difference() {
    translate([-8,-3,0]) cube([16,6,24]);
    for(x=[-4,4]) bore(x,0,2.4,24);
}
else assert(false,"Unknown part");
