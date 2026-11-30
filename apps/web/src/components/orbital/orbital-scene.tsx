"use client";

import { useEffect, useRef } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { COLORS, type Graph } from "@/lib/orbital";

export type CameraAction = "reset" | "fit" | "focus" | "in" | "out" | "left" | "right" | "up" | "down" | "panLeft" | "panRight";
export interface SceneProps {
  graph: Graph; globe: boolean; reduced: boolean; epoch: number; selected: string; detailed: boolean;
  action: {name: CameraAction; serial: number}; label: string; countLabel: string;
  onSelect: (id: string)=>void; onState: (state: "ready"|"unavailable"|"lost")=>void;
}

/** Imperative Three boundary. No scene resources live outside this effect. */
export default function OrbitalScene({graph,globe,reduced,epoch,selected,detailed,action,label,countLabel,onSelect,onState}:SceneProps) {
  const host=useRef<HTMLDivElement>(null);
  const api=useRef<{command:(a:CameraAction)=>void;select:(id:string)=>void;preferences:()=>void}|null>(null);
  const selection=useRef(selected);
  const preferences=useRef({detailed,reduced});
  const cameraMemory=useRef<{position:number[];target:number[];width:number}|null>(null);
  useEffect(()=>{
    const container=host.current;if(!container)return;
    let renderer:THREE.WebGLRenderer;
    try {renderer=new THREE.WebGLRenderer({antialias:window.innerWidth>=768,alpha:true,powerPreference:"low-power"});}
    catch {onState("unavailable");return;}
    const canvas=renderer.domElement;canvas.setAttribute("aria-label",label);canvas.setAttribute("role","img");
    canvas.dataset.hosts=String(globe?0:graph.nodes.length);canvas.dataset.edges=String(globe?0:graph.edges.length);
    canvas.dataset.testid="orbital-canvas";container.appendChild(canvas);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio,window.innerWidth<768?1:1.5));
    renderer.setClearColor(0x05080f,globe?1:.28);renderer.outputColorSpace=THREE.SRGBColorSpace;
    renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1.15;
    const scene=new THREE.Scene();scene.fog=new THREE.FogExp2(0x05080f,.018);
    const camera=new THREE.PerspectiveCamera(40,1,.1,120);camera.position.set(9,4.2,12);
    const controls=new OrbitControls(camera,canvas);controls.enableDamping=!preferences.current.reduced;controls.dampingFactor=.14;
    controls.minDistance=3;controls.maxDistance=100;controls.maxPolarAngle=Math.PI-.16;controls.minPolarAngle=.16;
    if(cameraMemory.current){camera.position.fromArray(cameraMemory.current.position);controls.target.fromArray(cameraMemory.current.target);}
    const disposables: {dispose:()=>void}[]=[];
    const own=<T extends {dispose:()=>void}>(object:T)=>{disposables.push(object);return object;};
    if(globe){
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
    } else {
      const grid=new THREE.PolarGridHelper(6,12,3,48,0x1c2c46,0x22334f);
      grid.position.y=-3.8;
      const gridMaterial=grid.material as THREE.LineBasicMaterial;
      gridMaterial.transparent=true;gridMaterial.opacity=.5;gridMaterial.depthWrite=false;
      own(grid);scene.add(grid);
    }
    const points=own(new THREE.SphereGeometry(.065,12,8));
    const material=own(new THREE.MeshBasicMaterial({color:0xffffff}));
    const hosts=new THREE.InstancedMesh(points,material,Math.max(1,graph.nodes.length));hosts.count=globe?0:graph.nodes.length;scene.add(hosts);
    const dummy=new THREE.Object3D();graph.nodes.forEach((node,i)=>{dummy.position.set(...node.position);dummy.scale.setScalar(1+Math.min(node.events.length,50)/60);dummy.updateMatrix();hosts.setMatrixAt(i,dummy.matrix);hosts.setColorAt(i,new THREE.Color(COLORS[node.severity]));});
    const nodeMap=new Map(graph.nodes.map(n=>[n.id,n]));
    const edgeMap=new Map(graph.edges.map(e=>[e.id,e]));
    const vertices:number[]=[],colors:number[]=[],owners:string[]=[];
    if(!globe) for(const edge of graph.edges){
      const a=new THREE.Vector3(...nodeMap.get(edge.source)!.position),b=new THREE.Vector3(...nodeMap.get(edge.target)!.position);
      const mid=a.clone().add(b).multiplyScalar(.68);if(a.distanceTo(b)<.01)mid.add(new THREE.Vector3(.8,.8,0));
      const curve=a.equals(b)
        ?new THREE.CubicBezierCurve3(a,a.clone().add(new THREE.Vector3(.85,.75,0)),a.clone().add(new THREE.Vector3(-.8,.75,0)),b)
        :new THREE.QuadraticBezierCurve3(a,mid,b);
      const path=curve.getPoints(12);
      const c=new THREE.Color(COLORS[edge.severity]);
      const segment=(from:THREE.Vector3,to:THREE.Vector3)=>{
        vertices.push(...from.toArray(),...to.toArray());colors.push(c.r,c.g,c.b,c.r,c.g,c.b);owners.push(edge.id);
      };
      for(let j=0;j<12;j++)segment(path[j]!,path[j+1]!);
      const tip=curve.getPoint(.75);
      const direction=curve.getTangent(.75);
      const side=new THREE.Vector3().crossVectors(direction,Math.abs(direction.y)>.9?new THREE.Vector3(1,0,0):new THREE.Vector3(0,1,0)).normalize();
      const tail=tip.clone().addScaledVector(direction,-.24);
      segment(tip,tail.clone().addScaledVector(side,.11));segment(tip,tail.addScaledVector(side,-.11));
    }
    const lines=new THREE.LineSegments(own(new THREE.BufferGeometry().setAttribute("position",new THREE.Float32BufferAttribute(vertices,3)).setAttribute("color",new THREE.Float32BufferAttribute(colors,3))),own(new THREE.LineBasicMaterial({vertexColors:true,transparent:true,opacity:.64,depthWrite:false})));scene.add(lines);
    const marker=new THREE.Mesh(own(new THREE.SphereGeometry(.22,16,12)),own(new THREE.MeshBasicMaterial({color:0xdce9ff,wireframe:true})));marker.visible=false;scene.add(marker);
    // Keep labels hidden until the first projection applies collision and budget rules.
    // Locale/context changes can replace the canvas between browser frames.
    const labels=(globe?[]:graph.nodes.slice()).sort((a,b)=>b.events.length-a.events.length||a.id.localeCompare(b.id)).map(n=>{const el=document.createElement("span");el.hidden=true;el.className="orb-node-label";el.textContent=n.ip;el.setAttribute("aria-hidden","true");container.appendChild(el);return {el,node:n,world:new THREE.Vector3(...n.position)};});
    const projected=new THREE.Vector3();
    const networkBounds=new THREE.Sphere(new THREE.Vector3(),5.35);
    const initialHeading=new THREE.Vector3(9,4.2,12).normalize();
    let frame=0,alive=true,lost=false,fitDistance=15,lastWidth=cameraMemory.current?.width??0,draws=0,active=selection.current,hovered="";
    const schedule=()=>{if(!alive||lost||document.hidden||frame)return;frame=requestAnimationFrame(draw);};
    const draw=()=>{
      frame=0;if(!alive||lost||document.hidden)return;
      const moved=controls.update();renderer.render(scene,camera);
      canvas.dataset.frames=String(++draws);
      const width=container.clientWidth,height=container.clientHeight;
      const selectedEdge=edgeMap.get(active);
      const priority=(id:string)=>id===active?3:id===hovered?2:selectedEdge&&(id===selectedEdge.source||id===selectedEdge.target)?1:0;
      const placed:{x:number;y:number;w:number;h:number}[]=[];
      const ordered=[...labels].sort((a,b)=>priority(b.node.id)-priority(a.node.id));
      const budget=Math.min(width<500?3:6,camera.position.distanceTo(controls.target)>22?4:6);
      for(const {el,node,world} of ordered){
        const p=projected.copy(world).project(camera);
        if(p.z>1||p.z<0||Math.abs(p.x)>.94||Math.abs(p.y)>.83||placed.length>=budget){el.hidden=true;continue;}
        el.hidden=false;
        const {width:w,height:h}=el.getBoundingClientRect();
        const px=(p.x*.5+.5)*width,py=(-p.y*.5+.5)*height;
        const x=Math.max(10,Math.min(width-w-10,px+10)),y=Math.max(48,Math.min(height-h-84,py-8));
        if(placed.some(r=>x<r.x+r.w+8&&x+w+8>r.x&&y<r.y+r.h+5&&y+h+5>r.y)){el.hidden=true;continue;}
        placed.push({x,y,w,h});el.dataset.x=String(px);el.dataset.y=String(py);el.dataset.selected=String(priority(node.id)>0);el.style.transform=`translate(${x}px,${y}px)`;
      }
      canvas.dataset.visibleLabels=String(placed.length);canvas.dataset.selected=active;
      canvas.dataset.camera=camera.position.toArray().map(n=>n.toFixed(3)).join(',');
      canvas.dataset.target=controls.target.toArray().map(n=>n.toFixed(3)).join(',');
      canvas.dataset.reduced=String(preferences.current.reduced);
      canvas.dataset.drawCalls=String(renderer.info.render.calls);canvas.dataset.geometries=String(renderer.info.memory.geometries);canvas.dataset.textures=String(renderer.info.memory.textures);
      canvas.dataset.triangles=String(renderer.info.render.triangles);canvas.dataset.dpr=String(renderer.getPixelRatio());
      if(moved&&controls.enableDamping)schedule();
    };
    const resizeToContainer=()=>{
      const w=container.clientWidth,h=container.clientHeight;if(!w||!h||lost)return;
      renderer.setPixelRatio(Math.min(devicePixelRatio,w<500?1:1.5));renderer.setSize(w,h);
      camera.aspect=w/h;
      const halfVertical=THREE.MathUtils.degToRad(camera.fov/2);
      const halfHorizontal=Math.atan(Math.tan(halfVertical)*camera.aspect);
      fitDistance=Math.max(15,networkBounds.radius/Math.sin(Math.min(halfHorizontal,halfVertical)*.86));
      if(!lastWidth)camera.position.copy(initialHeading).multiplyScalar(fitDistance);
      lastWidth=w;camera.updateProjectionMatrix();controls.update();schedule();
    };
    const resize=new ResizeObserver(resizeToContainer);resize.observe(container);
    // Font swaps can resize labels without resizing the scene, including in reduced-motion mode.
    document.fonts.addEventListener("loadingdone",schedule);
    const onLost=(e:Event)=>{e.preventDefault();lost=true;cancelAnimationFrame(frame);frame=0;onState("lost");};
    const onRestore=()=>{lost=false;resizeToContainer();onState("ready");};
    const visible=()=>{if(document.hidden){cancelAnimationFrame(frame);frame=0;}else schedule();};
    canvas.addEventListener("webglcontextlost",onLost);canvas.addEventListener("webglcontextrestored",onRestore);document.addEventListener("visibilitychange",visible);
    controls.addEventListener("change",schedule);
    const ray=new THREE.Raycaster();ray.params.Line!.threshold=.09;
    const pointers=new Set<number>();
    let down:[number,number]=[0,0],multiple=false;
    const pointerDown=(e:PointerEvent)=>{
      if(!pointers.size)multiple=false;
      pointers.add(e.pointerId);multiple ||= pointers.size>1;
      down=[e.clientX,e.clientY];
    };
    const cancelPointer=(e:PointerEvent)=>{pointers.delete(e.pointerId);};
    const pick=(e:PointerEvent)=>{
      if(!pointers.delete(e.pointerId)||globe||lost||multiple||e.button!==0||Math.hypot(e.clientX-down[0],e.clientY-down[1])>5)return;
      const bounds=canvas.getBoundingClientRect();ray.setFromCamera(new THREE.Vector2((e.clientX-bounds.left)/bounds.width*2-1,-(e.clientY-bounds.top)/bounds.height*2+1),camera);
      const node=ray.intersectObject(hosts)[0];if(node?.instanceId!==undefined){onSelect(graph.nodes[node.instanceId]!.id);return;}
      const edge=ray.intersectObject(lines)[0];if(edge?.index!==undefined){const id=owners[Math.floor(edge.index/2)];if(id)onSelect(id);}
    };
    canvas.addEventListener("pointerdown",pointerDown);canvas.addEventListener("pointerup",pick);canvas.addEventListener("pointercancel",cancelPointer);
    const hover=(e:PointerEvent)=>{if(globe||e.buttons||lost||e.pointerType==="touch")return;const bounds=canvas.getBoundingClientRect();ray.setFromCamera(new THREE.Vector2((e.clientX-bounds.left)/bounds.width*2-1,-(e.clientY-bounds.top)/bounds.height*2+1),camera);const hit=ray.intersectObject(hosts)[0];const n=hit?.instanceId===undefined?null:graph.nodes[hit.instanceId];const next=n?.id??"";if(next!==hovered){hovered=next;schedule();}if(n){canvas.title=`${n.ip} · ${n.events.length} ${countLabel}`;return;}const line=ray.intersectObject(lines)[0];const id=line?.index===undefined?undefined:owners[Math.floor(line.index/2)];const edge=id?edgeMap.get(id):undefined;canvas.title=edge?`${nodeMap.get(edge.source)!.ip} → ${nodeMap.get(edge.target)!.ip} · ${edge.protocol} · ${edge.events.length} ${countLabel}`:"";};
    const clearHover=()=>{canvas.title="";if(hovered){hovered="";schedule();}};
    canvas.addEventListener("pointermove",hover);canvas.addEventListener("pointerleave",clearHover);
    const select=(id:string)=>{
      active=nodeMap.has(id)||edgeMap.has(id)?id:"";
      const node=nodeMap.get(active);
      marker.visible=!!node&&!globe;if(node)marker.position.set(...node.position);
      const related=new Set<string>();
      const endpoints=new Set([active]);
      for(const edge of graph.edges)if(edge.id===active||edge.source===active||edge.target===active){
        related.add(edge.id);endpoints.add(edge.source);endpoints.add(edge.target);
      }
      const attribute=lines.geometry.getAttribute("color");
      owners.forEach((owner,i)=>{
        const offset=i*6;
        const weight=Math.min(1,.52+Math.log2(edgeMap.get(owner)!.events.length)*.12);
        const strength=related.has(owner)?1:active?.10:preferences.current.detailed?.86:.56;
        for(let j=0;j<6;j++)attribute.array[offset+j]=colors[offset+j]!*strength*weight;
      });
      attribute.needsUpdate=true;
      graph.nodes.forEach((n,i)=>hosts.setColorAt(i,new THREE.Color(COLORS[n.severity]).multiplyScalar(!active||endpoints.has(n.id)?1:.3)));
      if(hosts.instanceColor)hosts.instanceColor.needsUpdate=true;
      schedule();
    };
    api.current={select,preferences:()=>{
      controls.enableDamping=!preferences.current.reduced;select(active);
    },command:(name)=>{
      if(name==="reset"||name==="fit"){
        const heading=name==="reset"?initialHeading:camera.position.clone().sub(controls.target).normalize();
        controls.target.copy(networkBounds.center);camera.position.copy(heading).multiplyScalar(fitDistance).add(controls.target);
      } else if(name==="focus"){
        const node=nodeMap.get(active),edge=edgeMap.get(active);
        if(globe||!node&&!edge)return;
        const target=new THREE.Vector3(...(node??nodeMap.get(edge!.source)!).position);
        const end=edge?new THREE.Vector3(...nodeMap.get(edge.target)!.position):target;
        const distance=edge?Math.max(7,target.distanceTo(end)/networkBounds.radius*fitDistance*.53):6;
        const heading=camera.position.clone().sub(controls.target).normalize();
        controls.target.copy(target).lerp(end,.5);camera.position.copy(heading).multiplyScalar(distance).add(controls.target);
      }
      else if(name==="in"||name==="out"){camera.position.sub(controls.target).multiplyScalar(name==="in"?.85:1.18).add(controls.target);}
      else if(name==="panLeft"||name==="panRight"){const offset=new THREE.Vector3().setFromMatrixColumn(camera.matrix,0).multiplyScalar(name==="panLeft"?-.6:.6);camera.position.add(offset);controls.target.add(offset);}
      else {const offset=camera.position.clone().sub(controls.target);offset.applyAxisAngle(name==="up"||name==="down"?new THREE.Vector3().setFromMatrixColumn(camera.matrix,0):new THREE.Vector3(0,1,0),name==="left"||name==="up"?.15:-.15);camera.position.copy(controls.target).add(offset);}
      controls.update();schedule();
    }};
    select(selection.current);onState("ready");schedule();
    return ()=>{
      cameraMemory.current={position:camera.position.toArray(),target:controls.target.toArray(),width:lastWidth};
      alive=false;api.current=null;cancelAnimationFrame(frame);resize.disconnect();controls.removeEventListener("change",schedule);controls.dispose();
      document.fonts.removeEventListener("loadingdone",schedule);
      canvas.removeEventListener("webglcontextlost",onLost);canvas.removeEventListener("webglcontextrestored",onRestore);canvas.removeEventListener("pointerdown",pointerDown);canvas.removeEventListener("pointerup",pick);canvas.removeEventListener("pointermove",hover);document.removeEventListener("visibilitychange",visible);
      canvas.removeEventListener("pointercancel",cancelPointer);canvas.removeEventListener("pointerleave",clearHover);
      labels.forEach(l=>l.el.remove());hosts.dispose();disposables.forEach(d=>d.dispose());renderer.dispose();renderer.forceContextLoss();canvas.remove();scene.clear();
      document.dispatchEvent(new CustomEvent("agnobet:orbital-disposed",{detail:{resources:disposables.length,geometries:renderer.info.memory.geometries,textures:renderer.info.memory.textures}}));
    };
  },[graph,globe,epoch,label,countLabel,onSelect,onState]);
  useEffect(()=>{if(action.serial)api.current?.command(action.name);},[action]);
  useEffect(()=>{selection.current=selected;api.current?.select(selected);},[selected]);
  useEffect(()=>{preferences.current={detailed,reduced};api.current?.preferences();},[detailed,reduced]);
  return <div ref={host} className="orb-webgl" />;
}
