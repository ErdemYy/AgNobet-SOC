"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { COLORS, type Graph } from "@/lib/orbital";

export type CameraAction = "reset" | "in" | "out" | "left" | "right" | "up" | "down" | "panLeft" | "panRight";
export interface SceneProps {
  graph: Graph; globe: boolean; reduced: boolean; epoch: number; selected: string; detailed: boolean;
  action: {name: CameraAction; serial: number}; label: string; countLabel: string;
  onSelect: (id: string)=>void; onState: (state: "ready"|"unavailable"|"lost")=>void;
}

/** Imperative Three boundary. No scene resources live outside this effect. */
export default function OrbitalScene({graph,globe,reduced,epoch,selected,detailed,action,label,countLabel,onSelect,onState}:SceneProps) {
  const host=useRef<HTMLDivElement>(null);
  const api=useRef<{command:(a:CameraAction)=>void;select:(id:string)=>void}|null>(null);
  const selection=useRef(selected);
  const cameraMemory=useRef<{position:number[];target:number[];width:number}|null>(null);
  useEffect(()=>{
    const container=host.current;if(!container)return;
    let renderer:THREE.WebGLRenderer;
    try {renderer=new THREE.WebGLRenderer({antialias:window.innerWidth>=768,alpha:false,powerPreference:"low-power"});}
    catch {onState("unavailable");return;}
    const canvas=renderer.domElement;canvas.setAttribute("aria-label",label);canvas.setAttribute("role","img");
    canvas.dataset.hosts=String(globe?0:graph.nodes.length);canvas.dataset.edges=String(globe?0:graph.edges.length);
    canvas.dataset.testid="orbital-canvas";container.appendChild(canvas);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio,window.innerWidth<768?1:1.5));
    renderer.setClearColor(0x05080f);renderer.outputColorSpace=THREE.SRGBColorSpace;
    renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.15;
    const scene=new THREE.Scene();scene.fog=new THREE.FogExp2(0x05080f,.018);
    const camera=new THREE.PerspectiveCamera(40,1,.1,120);camera.position.set(9,4.2,12);
    const controls=new OrbitControls(camera,canvas);controls.enableDamping=!reduced;controls.dampingFactor=.14;
    controls.minDistance=7;controls.maxDistance=60;controls.maxPolarAngle=Math.PI-.16;controls.minPolarAngle=.16;
    if(cameraMemory.current){camera.position.fromArray(cameraMemory.current.position);controls.target.fromArray(cameraMemory.current.target);}
    const disposables: {dispose:()=>void}[]=[];
    const own=<T extends {dispose:()=>void}>(object:T)=>{disposables.push(object);return object;};
    scene.add(new THREE.HemisphereLight(0x8fbdff,0x02040c,.8));
    const sun=new THREE.DirectionalLight(0xb3d4ff,4);sun.position.set(-5,6,7);scene.add(sun);
    const rim=new THREE.DirectionalLight(0x3568ff,5);rim.position.set(3,1,-5);scene.add(rim);
    const fill=new THREE.DirectionalLight(0x223d85,.7);fill.position.set(6,-4,3);scene.add(fill);
    const surface=own(new THREE.SphereGeometry(2.55,80,48));
    const skin=own(new THREE.MeshPhysicalMaterial({color:0x0d2546,emissive:0x01040a,roughness:.58,metalness:.32,clearcoat:.4,clearcoatRoughness:.48}));
    // Original mathematical surface grain; no geographic features or external textures.
    skin.onBeforeCompile=shader=>{
      shader.vertexShader=shader.vertexShader.replace('#include <common>','#include <common>\nvarying vec3 orbitalPosition;').replace('#include <begin_vertex>','#include <begin_vertex>\norbitalPosition=position;');
      shader.fragmentShader=shader.fragmentShader.replace('#include <common>','#include <common>\nvarying vec3 orbitalPosition;').replace('#include <color_fragment>','#include <color_fragment>\nfloat grain=sin(orbitalPosition.y*85.0+sin(orbitalPosition.x*18.0)*1.4)*sin(orbitalPosition.z*71.0);\ndiffuseColor.rgb*=0.88+0.12*grain;');
    };
    const planet=new THREE.Mesh(surface,skin);scene.add(planet);
    const grid=new THREE.Mesh(own(new THREE.SphereGeometry(2.565,48,24)),own(new THREE.MeshBasicMaterial({color:0x477eb3,wireframe:true,transparent:true,opacity:.055})));scene.add(grid);
    const halo=new THREE.Mesh(own(new THREE.SphereGeometry(2.83,64,40)),own(new THREE.ShaderMaterial({
      transparent:true,side:THREE.BackSide,depthWrite:false,blending:THREE.AdditiveBlending,
      vertexShader:"varying vec3 n; varying vec3 v; void main(){vec4 p=modelViewMatrix*vec4(position,1.0);n=normalize(normalMatrix*normal);v=normalize(-p.xyz);gl_Position=projectionMatrix*p;}",
      fragmentShader:"varying vec3 n; varying vec3 v; void main(){float f=pow(1.0-abs(dot(normalize(n),normalize(v))),4.0);gl_FragColor=vec4(0.16,0.42,1.0,f*0.54);}",
    })));scene.add(halo);
    for(const [radius,tilt] of [[3.2,.28],[5.7,-.18]] as const) {
      const points=Array.from({length:129},(_,i)=>new THREE.Vector3(Math.cos(i*Math.PI/64)*radius,0,Math.sin(i*Math.PI/64)*radius));
      const ring=new THREE.Line(own(new THREE.BufferGeometry().setFromPoints(points)),own(new THREE.LineBasicMaterial({color:0x315a91,transparent:true,opacity:.24})));ring.rotation.z=tilt;scene.add(ring);
    }
    const starPositions=new Float32Array(96*3);for(let i=0;i<96;i++){const a=i*2.39996;starPositions[i*3]=Math.sin(a)*18;starPositions[i*3+1]=Math.cos(i*.73)*12;starPositions[i*3+2]=-8-Math.abs(Math.cos(a))*12;}
    const stars=new THREE.Points(own(new THREE.BufferGeometry().setAttribute("position",new THREE.BufferAttribute(starPositions,3))),own(new THREE.PointsMaterial({color:0x7f9fcd,size:.025,transparent:true,opacity:.4})));scene.add(stars);
    const points=own(new THREE.SphereGeometry(.065,12,8));
    const material=own(new THREE.MeshBasicMaterial({color:0xffffff}));
    const hosts=new THREE.InstancedMesh(points,material,Math.max(1,graph.nodes.length));hosts.count=globe?0:graph.nodes.length;scene.add(hosts);
    const dummy=new THREE.Object3D();graph.nodes.forEach((node,i)=>{dummy.position.set(...node.position);dummy.scale.setScalar(1+Math.min(node.events.length,50)/60);dummy.updateMatrix();hosts.setMatrixAt(i,dummy.matrix);hosts.setColorAt(i,new THREE.Color(COLORS[node.severity]));});
    const nodeMap=new Map(graph.nodes.map(n=>[n.id,n]));const vertices:number[]=[],colors:number[]=[],owners:string[]=[];
    if(!globe) for(const edge of graph.edges){
      const a=new THREE.Vector3(...nodeMap.get(edge.source)!.position),b=new THREE.Vector3(...nodeMap.get(edge.target)!.position);
      const mid=a.clone().add(b).multiplyScalar(.68);if(a.distanceTo(b)<.01)mid.add(new THREE.Vector3(.8,.8,0));
      const path=new THREE.QuadraticBezierCurve3(a,mid,b).getPoints(12);const c=new THREE.Color(COLORS[edge.severity]);
      for(let j=0;j<12;j++){vertices.push(...path[j]!.toArray(),...path[j+1]!.toArray());colors.push(c.r,c.g,c.b,c.r,c.g,c.b);owners.push(edge.id);}
    }
    const lines=new THREE.LineSegments(own(new THREE.BufferGeometry().setAttribute("position",new THREE.Float32BufferAttribute(vertices,3)).setAttribute("color",new THREE.Float32BufferAttribute(colors,3))),own(new THREE.LineBasicMaterial({vertexColors:true,transparent:true,opacity:.64,depthWrite:false})));scene.add(lines);
    const marker=new THREE.Mesh(own(new THREE.SphereGeometry(.22,16,12)),own(new THREE.MeshBasicMaterial({color:0xdce9ff,wireframe:true})));marker.visible=false;scene.add(marker);
    // Keep labels hidden until the first projection applies collision and budget rules.
    // Locale/context changes can replace the canvas between browser frames.
    const labels=graph.nodes.slice().sort((a,b)=>b.events.length-a.events.length||a.id.localeCompare(b.id)).map(n=>{const el=document.createElement("span");el.hidden=true;el.className="orb-node-label";el.textContent=n.ip;el.setAttribute("aria-hidden","true");container.appendChild(el);return {el,node:n};});
    if(globe) labels.forEach(l=>l.el.hidden=true);
    let frame=0,alive=true,lost=false,fitDistance=15,lastWidth=cameraMemory.current?.width??0,draws=0,active=selection.current,hovered="";
    const schedule=()=>{if(!alive||lost||document.hidden||frame)return;frame=requestAnimationFrame(draw);};
    const draw=()=>{
      frame=0;if(!alive||lost||document.hidden)return;
      const moved=controls.update();renderer.render(scene,camera);
      canvas.dataset.frames=String(++draws);
      const width=container.clientWidth,height=container.clientHeight;
      const selectedEdge=graph.edges.find(e=>e.id===active);
      const priority=(id:string)=>id===active?3:id===hovered?2:selectedEdge&&(id===selectedEdge.source||id===selectedEdge.target)?1:0;
      const placed:{x:number;y:number;w:number;h:number}[]=[];
      const ordered=[...labels].sort((a,b)=>priority(b.node.id)-priority(a.node.id));
      const budget=width<500?3:6;
      for(const {el,node} of ordered){
        el.hidden=true;if(globe)continue;
        const world=new THREE.Vector3(...node.position),p=world.clone().project(camera);
        const occlusion=new THREE.Ray(camera.position,world.clone().sub(camera.position).normalize()).intersectSphere(new THREE.Sphere(new THREE.Vector3(),2.56),new THREE.Vector3());
        if(p.z>1||p.z<0||Math.abs(p.x)>.94||Math.abs(p.y)>.83||(occlusion&&occlusion.distanceTo(camera.position)<world.distanceTo(camera.position)-.1))continue;
        if(placed.length>=budget&&priority(node.id)===0)continue;
        el.hidden=false;const w=el.offsetWidth,h=el.offsetHeight;
        const px=(p.x*.5+.5)*width,py=(-p.y*.5+.5)*height;
        const x=Math.max(10,Math.min(width-w-10,px+10)),y=Math.max(48,Math.min(height-h-84,py-8));
        if(placed.some(r=>x<r.x+r.w+8&&x+w+8>r.x&&y<r.y+r.h+5&&y+h+5>r.y)){el.hidden=true;continue;}
        placed.push({x,y,w,h});el.dataset.x=String(px);el.dataset.y=String(py);el.dataset.selected=String(priority(node.id)>0);el.style.transform=`translate(${x}px,${y}px)`;
      }
      canvas.dataset.visibleLabels=String(placed.length);canvas.dataset.selected=active;
      canvas.dataset.camera=camera.position.toArray().map(n=>n.toFixed(3)).join(',');
      canvas.dataset.reduced=String(reduced);
      canvas.dataset.drawCalls=String(renderer.info.render.calls);canvas.dataset.geometries=String(renderer.info.memory.geometries);canvas.dataset.textures=String(renderer.info.memory.textures);
      canvas.dataset.triangles=String(renderer.info.render.triangles);canvas.dataset.dpr=String(renderer.getPixelRatio());
      if(moved&&!reduced)schedule();
    };
    const resize=new ResizeObserver(()=>{const w=container.clientWidth,h=container.clientHeight;if(!w||!h)return;renderer.setPixelRatio(Math.min(devicePixelRatio,window.innerWidth<768?1:1.5));renderer.setSize(w,h);camera.aspect=w/h;fitDistance=Math.max(15,6.1/(Math.tan(THREE.MathUtils.degToRad(20))*camera.aspect));if(w!==lastWidth){camera.position.sub(controls.target).normalize().multiplyScalar(fitDistance).add(controls.target);lastWidth=w;}camera.updateProjectionMatrix();controls.update();schedule();});resize.observe(container);
    const onLost=(e:Event)=>{e.preventDefault();lost=true;cancelAnimationFrame(frame);frame=0;onState("lost");};
    const onRestore=()=>{lost=false;onState("ready");schedule();};
    const visible=()=>{if(document.hidden){cancelAnimationFrame(frame);frame=0;}else schedule();};
    canvas.addEventListener("webglcontextlost",onLost);canvas.addEventListener("webglcontextrestored",onRestore);document.addEventListener("visibilitychange",visible);
    controls.addEventListener("change",schedule);
    const ray=new THREE.Raycaster();ray.params.Line!.threshold=.09;
    let down:[number,number]=[0,0];
    const pointerDown=(e:PointerEvent)=>{down=[e.clientX,e.clientY];};
    const pick=(e:PointerEvent)=>{if(globe||Math.hypot(e.clientX-down[0],e.clientY-down[1])>5)return;
      const bounds=canvas.getBoundingClientRect();ray.setFromCamera(new THREE.Vector2((e.clientX-bounds.left)/bounds.width*2-1,-(e.clientY-bounds.top)/bounds.height*2+1),camera);
      const node=ray.intersectObject(hosts)[0];if(node?.instanceId!==undefined){onSelect(graph.nodes[node.instanceId]!.id);return;}
      const edge=ray.intersectObject(lines)[0];if(edge?.index!==undefined){const id=owners[Math.floor(edge.index/2)];if(id)onSelect(id);}
    };
    canvas.addEventListener("pointerdown",pointerDown);canvas.addEventListener("pointerup",pick);
    const hover=(e:PointerEvent)=>{if(globe||e.buttons||lost)return;const bounds=canvas.getBoundingClientRect();ray.setFromCamera(new THREE.Vector2((e.clientX-bounds.left)/bounds.width*2-1,-(e.clientY-bounds.top)/bounds.height*2+1),camera);const hit=ray.intersectObject(hosts)[0];const n=hit?.instanceId===undefined?null:graph.nodes[hit.instanceId];const next=n?.id??"";if(next!==hovered){hovered=next;schedule();}if(n){canvas.title=`${n.ip} · ${n.events.length} ${countLabel}`;return;}const line=ray.intersectObject(lines)[0];const id=line?.index===undefined?null:owners[Math.floor(line.index/2)];const edge=graph.edges.find(e=>e.id===id);canvas.title=edge?`${nodeMap.get(edge.source)!.ip} → ${nodeMap.get(edge.target)!.ip} · ${edge.protocol} · ${edge.events.length} ${countLabel}`:"";};
    canvas.addEventListener("pointermove",hover);
    const select=(id:string)=>{active=id;const node=nodeMap.get(id);marker.visible=!!node&&!globe;if(node)marker.position.set(...node.position);
      const related=new Set(graph.edges.filter(e=>e.id===id||e.source===id||e.target===id).map(e=>e.id));
      const attribute=lines.geometry.getAttribute("color");owners.forEach((owner,i)=>{const offset=i*6;const strength=related.has(owner)?1:active?.08:detailed?.52:.2;for(let j=0;j<6;j++)attribute.array[offset+j]=colors[offset+j]!*strength;});attribute.needsUpdate=true;
      graph.nodes.forEach((n,i)=>hosts.setColorAt(i,new THREE.Color(COLORS[n.severity]).multiplyScalar(!active||n.id===active||graph.edges.some(e=>related.has(e.id)&&(e.source===n.id||e.target===n.id))?1:.3)));if(hosts.instanceColor)hosts.instanceColor.needsUpdate=true;schedule();};
    api.current={select,command:(name)=>{
      if(name==="reset"){camera.position.set(9,4.2,12).normalize().multiplyScalar(fitDistance);controls.target.set(0,0,0);}
      else if(name==="in"||name==="out"){camera.position.sub(controls.target).multiplyScalar(name==="in"?.85:1.18).add(controls.target);}
      else if(name==="panLeft"||name==="panRight"){const offset=new THREE.Vector3().setFromMatrixColumn(camera.matrix,0).multiplyScalar(name==="panLeft"?-.6:.6);camera.position.add(offset);controls.target.add(offset);}
      else {const offset=camera.position.clone().sub(controls.target);offset.applyAxisAngle(name==="up"||name==="down"?new THREE.Vector3().setFromMatrixColumn(camera.matrix,0):new THREE.Vector3(0,1,0),name==="left"||name==="up"?.15:-.15);camera.position.copy(controls.target).add(offset);}
      controls.update();schedule();
    }};
    select(selection.current);onState("ready");schedule();
    return ()=>{
      cameraMemory.current={position:camera.position.toArray(),target:controls.target.toArray(),width:lastWidth};
      alive=false;api.current=null;cancelAnimationFrame(frame);resize.disconnect();controls.removeEventListener("change",schedule);controls.dispose();
      canvas.removeEventListener("webglcontextlost",onLost);canvas.removeEventListener("webglcontextrestored",onRestore);canvas.removeEventListener("pointerdown",pointerDown);canvas.removeEventListener("pointerup",pick);canvas.removeEventListener("pointermove",hover);document.removeEventListener("visibilitychange",visible);
      labels.forEach(l=>l.el.remove());hosts.dispose();disposables.forEach(d=>d.dispose());renderer.dispose();renderer.forceContextLoss();canvas.remove();scene.clear();
      document.dispatchEvent(new CustomEvent("agnobet:orbital-disposed",{detail:{resources:disposables.length,geometries:renderer.info.memory.geometries,textures:renderer.info.memory.textures}}));
    };
  },[graph,globe,reduced,epoch,label,countLabel,detailed,onSelect,onState]);
  useEffect(()=>{api.current?.command(action.name);},[action]);
  useEffect(()=>{selection.current=selected;api.current?.select(selected);},[selected]);
  return <div ref={host} className="orb-webgl" />;
}
