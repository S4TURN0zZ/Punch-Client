"use strict";
// Orthographic, depth-sorted cuboid viewer. All model input is inert data.
window.PunchModelViewer=function(canvas,skin,model){
 const ctx=canvas.getContext("2d"),img=new Image();let yaw=.6,pitch=-.13,zoom=1,panX=0,panY=0,drag=null,texture=false;
 const parts=[
 {origin:[-4,24,-4],size:[8,8,8],uv:[0,0],color:"#cfab91"},
 {origin:[-4,12,-2],size:[8,12,4],uv:[16,16],color:"#e4a72a"},
 {origin:[-8,12,-2],size:[4,12,4],uv:[40,16],color:"#e4a72a"},
 {origin:[4,12,-2],size:[4,12,4],uv:[32,48],color:"#e4a72a"},
 {origin:[-4,0,-2],size:[4,12,4],uv:[0,16],color:"#363c49"},
 {origin:[0,0,-2],size:[4,12,4],uv:[16,48],color:"#363c49"}];
 if(skin?.slim){parts[2].origin[0]=-7;parts[2].size[0]=3;parts[3].size[0]=3;}
 const faces=[[0,1,3,2],[5,4,6,7],[4,0,2,6],[1,5,7,3],[2,3,7,6],[4,5,1,0]];
 function render(){
  const w=canvas.width,h=canvas.height,scale=7.2*zoom;
  ctx.clearRect(0,0,w,h);ctx.fillStyle="#11151b";ctx.fillRect(0,0,w,h);
  ctx.fillStyle="#222832";ctx.beginPath();ctx.ellipse(w/2,h*.84,83*zoom,16*zoom,0,0,Math.PI*2);ctx.fill();
  const cos=Math.cos(yaw),sin=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
  const project=([x,y,z])=>{y-=16;const u=x*cos-z*sin,v=x*sin+z*cos;return [w/2+u*scale+panX,h*.49-(y*cp-v*sp)*scale+panY,y*sp+v*cp]};
  const polygons=[];
  for(const box of [...parts,...(model?.parts||[])]){
   if(!Array.isArray(box.origin)||!Array.isArray(box.size)||box.origin.length!==3||box.size.length!==3||!box.origin.concat(box.size).every(n=>typeof n==="number"&&Number.isFinite(n)&&Math.abs(n)<=72)||!/^#[a-f\d]{6}$/i.test(box.color))continue;
   const [x,y,z]=box.origin,[a,b,c]=box.size;
   const points=[[x,y,z],[x+a,y,z],[x,y+b,z],[x+a,y+b,z],[x,y,z+c],[x+a,y,z+c],[x,y+b,z+c],[x+a,y+b,z+c]].map(project);
   const [u,v]=box.uv||[0,0];const uv=[[u+c,v+c,a,b],[u+c+a+c,v+c,a,b],[u,v+c,c,b],[u+c+a,v+c,c,b],[u+c,v,a,c],[u+c+a,v,a,c]];
   for(let i=0;i<6;i++){const p=faces[i].map(j=>points[j]);polygons.push({p,depth:p.reduce((n,q)=>n+q[2],0)/4,color:box.color,face:i,uv:box.uv?uv[i]:null});}
  }
  polygons.sort((a,b)=>b.depth-a.depth);
  for(const f of polygons){
   const [p0,p1,p2,p3]=f.p;ctx.beginPath();ctx.moveTo(...p0.slice(0,2));for(const p of [p1,p2,p3])ctx.lineTo(...p.slice(0,2));ctx.closePath();ctx.fillStyle=f.color;ctx.fill();
   if(texture&&f.uv){const [u,v,a,b]=f.uv;if(v+b<=img.height){ctx.save();ctx.clip();ctx.imageSmoothingEnabled=false;ctx.setTransform((p2[0]-p3[0])/a,(p2[1]-p3[1])/a,(p0[0]-p3[0])/b,(p0[1]-p3[1])/b,p3[0],p3[1]);ctx.drawImage(img,u,v,a,b,0,0,a,b);ctx.restore();}}
   ctx.fillStyle=["#0003","#0005","#0006","#0002","#ffffff12","#0008"][f.face];ctx.fill();
  }
 }
 canvas.addEventListener("pointerdown",e=>{drag=[e.clientX,e.clientY,e.button===2||e.shiftKey];canvas.setPointerCapture(e.pointerId)});
 canvas.addEventListener("pointermove",e=>{if(!drag)return;const dx=e.clientX-drag[0],dy=e.clientY-drag[1],pan=drag[2];if(pan){panX+=dx*canvas.width/canvas.clientWidth;panY+=dy*canvas.height/canvas.clientHeight}else{yaw+=dx*.013;pitch=Math.max(-1.48,Math.min(1.48,pitch+dy*.01))}drag=[e.clientX,e.clientY,pan];render()});
 for(const event of ["pointerup","pointercancel","lostpointercapture"])canvas.addEventListener(event,()=>drag=null);
 canvas.addEventListener("contextmenu",e=>e.preventDefault());
 canvas.addEventListener("wheel",e=>{e.preventDefault();zoom=Math.max(.5,Math.min(2.2,zoom-e.deltaY*.001));render()},{passive:false});
 canvas.addEventListener("keydown",e=>{if(!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown","+","-","Home"].includes(e.key))return;e.preventDefault();if(e.key==="ArrowLeft")yaw-=.22;if(e.key==="ArrowRight")yaw+=.22;if(e.key==="ArrowUp")pitch=Math.max(-1.1,pitch-.14);if(e.key==="ArrowDown")pitch=Math.min(1.1,pitch+.14);if(e.key==="+")zoom=Math.min(2.2,zoom+.1);if(e.key==="-")zoom=Math.max(.5,zoom-.1);if(e.key==="Home"){yaw=.6;pitch=-.13;zoom=1;panX=panY=0}render()});
 img.onload=()=>{texture=img.width===64&&(img.height===64||img.height===32);render()};img.src=skin?.texture?.startsWith("data:image/png;base64,")?skin.texture:"/preview-skin.png";render();
 return {rotate(n){yaw+=n;render()},zoom(n){zoom=Math.max(.5,Math.min(2.2,zoom+n));render()},reset(){yaw=.6;pitch=-.13;zoom=1;panX=panY=0;render()},setModel(m){model=m;render()}};
};
