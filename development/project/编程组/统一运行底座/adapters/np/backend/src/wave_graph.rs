//! NP1.539 bitmap/effect boundary. Unknown source operations stay blocked.
//! Original registry oracle: H2/np/wave-object-r03/native-bitmap-registry-guest-r02.json.
use super::*;
use ethornell_vm::BitmapInfo;

#[derive(Clone,Debug)]
pub(crate) struct Bitmap {
    pub width:u32,pub height:u32,pub format:u32,pub bpp:u32,
    pub pixels:Vec<u8>,pub initialized:bool,pub generation:u32,pub auxiliary:[i32;2],
}
#[derive(Default)]
pub(crate) struct WaveGraph {
    pub bitmaps:BTreeMap<i32,Bitmap>,pub generation:u32,pub preserve_generation:bool,
    pub resources:Vec<JsonValue>,
    pub current:Option<BackF>,pub draw_enabled:i32,pub render_control:i32,
    pub motions:BTreeMap<u64,filter_motion::FilterMotion>,pub history:Vec<JsonValue>,
    pub waves:BTreeMap<i32,WaveTable>,pub ripple:Option<Ripple>,
    pub position:[i32;2],pub transform_a4:i32,
    pub pending_error:Option<String>,
}
#[derive(Debug)]
pub(crate) struct WaveTable{samples:Vec<[i16;2]>,row_len:usize}
#[derive(Clone,Debug)]
pub(crate) struct Ripple{pub bitmap:i32,pub map:i32,pub window:i32,pub slot:i32,pub strength:i32,pub phase:i32,pub flag:i32,
    bitmap_generation:u32,map_generation:u32,pub samples:Vec<[i16;2]>}
#[derive(Clone,Debug)]
pub(crate) struct BackF {
    pub primary:i32,pub secondary:i32,pub primary_xy:[i32;2],pub secondary_xy:[i32;2],
    pub primary_generation:u32,pub secondary_generation:Option<u32>,pub strength:i32,pub field_a8:i32,
}
impl WaveGraph {
    /// None matches the original renderer's no-write result after resource
    /// invalidation. It is distinct from a rendered black screen.
    pub fn render(&self,width:u32,height:u32)->VmResult<Option<Vec<u8>>>{
        if let Some(error)=self.pending_error.as_ref(){return Err(stop(error));}
        if self.draw_enabled==0{return Ok(None);}
        if self.position!=[0,0]||self.transform_a4!=0{return Err(stop("current background transform raster not verified"));}
        if let Some(o)=self.ripple.as_ref(){
            let Some(bg)=self.bitmaps.get(&o.bitmap)else{return Ok(None)};
            let Some(map)=self.bitmaps.get(&o.map)else{return Ok(None)};
            if bg.generation!=o.bitmap_generation||map.generation!=o.map_generation{return Ok(None);}
            if !bg.initialized||!map.initialized{return Err(stop("raster reads uninitialized bitmap"));}
            if bg.format!=1||map.format!=6||bg.width!=width||bg.height!=height||map.width!=width||map.height!=height{return Err(stop("type8 raster format/dimensions"));}
            return super::wave_raster::ripple(bg,map,&o.samples,o.flag!=0).map(Some).map_err(|e|stop(&e));
        }
        if let Some(o)=self.current.as_ref(){
            let Some(primary)=self.bitmaps.get(&o.primary)else{return Ok(None)};
            if primary.generation!=o.primary_generation{return Ok(None);}
            let secondary=if let Some(generation)=o.secondary_generation{
                let Some(b)=self.bitmaps.get(&o.secondary)else{return Ok(None)};
                if b.generation!=generation{return Ok(None);}Some(b)
            }else{None};
            if !primary.initialized||secondary.is_some_and(|b|!b.initialized){return Err(stop("BackF reads uninitialized bitmap"));}
            if primary.format!=1||secondary.is_some_and(|b|b.format!=1)||o.field_a8!=0{return Err(stop("BackF raster format/A8"));}
            if !(0..=256).contains(&o.strength){return Err(stop("BackF strength outside native blend range"));}
            return Ok(Some(super::wave_raster::backf(primary,secondary,o.primary_xy,o.secondary_xy,o.strength,width,height)));
        }Ok(None)
    }
    pub fn frame_summary(&self)->JsonValue{
        match self.render(1280,720){
            Ok(Some(p))=>json!({"rendered":true,"size":[1280,720],"native_bgra_sha256":sha256(&p),"first_pixel":&p[..4],"center_pixel":&p[(360*1280+640)*4..(360*1280+640)*4+4]}),
            Ok(None)=>json!({"rendered":false,"native_no_write":true}),
            Err(e)=>json!({"rendered":false,"error":e.to_string()}),
        }
    }
    pub fn mode(&self)->i32{if self.ripple.is_some(){8}else if self.current.is_some(){4}else{0}}
    pub fn strength(&self)->Option<i32>{self.ripple.as_ref().map(|o|o.strength).or_else(||self.current.as_ref().map(|o|o.strength))}
    pub fn set_strength(&mut self,value:i32)->VmResult<()>{
        if let Some(o)=self.ripple.as_ref(){let samples=self.wave_window(o.slot,o.phase,value,o.window)?;
            let o=self.ripple.as_mut().unwrap();o.strength=value;o.samples=samples;}
        else if let Some(o)=self.current.as_mut(){o.strength=value;}else{return Err(stop("no current background"));}
        Ok(())
    }
    fn wave_window(&self,slot:i32,phase:i32,strength:i32,window:i32)->VmResult<Vec<[i16;2]>>{
        let table=self.waves.get(&slot).ok_or_else(||stop("wave slot not registered"))?;
        if window<=0 || table.row_len==0{return Err(stop("wave window size invalid"));}
        let mut start=(0i32).wrapping_sub(phase.wrapping_mul(4));
        if start<0{start=(table.row_len as u32).wrapping_sub((0u32.wrapping_sub(start as u32))%table.row_len as u32)as i32;}
        let length=(window as usize).checked_mul(4).ok_or_else(||stop("wave window length overflow"))?;
        let end=(start as usize).checked_add(length).ok_or_else(||stop("wave window overflow"))?;
        let src=table.samples.get(start as usize..end).ok_or_else(||stop("wave window unavailable"))?;
        Ok(src.iter().map(|p|{let value=((p[0]as i32).wrapping_mul(strength)>>8)as i16;[value,value]}).collect())
    }
    fn phase(&mut self,phase:i32,strength:i32)->VmResult<()>{
        let o=self.ripple.as_ref().ok_or_else(||stop("phase requires live type8"))?;
        let strength=if strength as u32>256{o.strength}else{strength};
        let samples=self.wave_window(o.slot,phase,strength,o.window)?;
        let o=self.ripple.as_mut().unwrap();o.phase=phase;o.strength=strength;o.samples=samples;Ok(())
    }
    fn generate_wave(&mut self,a:&[i32])->VmResult<()>{
        if a.len()!=7 || !(0..8).contains(&a[0]) || a[1..].iter().any(|v|*v<0) || a[2]>800 || a[3]>30 || a[4]>30{return Err(stop("wave generator input domain unverified"));}
        self.waves.remove(&a[0]);
        let cycle=a[1].max(1)as usize*4;let lead=a[3]as usize;let trail=a[4]as usize;let height=a[5].max(1)as usize;let count=a[6].max(1)as usize;
        let row=cycle.checked_mul(lead+trail+1).and_then(|v|v.checked_mul(height)).ok_or_else(||stop("wave size overflow"))?;
        let total=row.checked_mul(count).filter(|v|*v<=4*1024*1024).ok_or_else(||stop("wave allocation budget"))?;
        let mut samples=Vec::with_capacity(total);
        for _ in 0..count{
            samples.resize(samples.len()+row/height*(height-1),[0,0]);
            for shift in (1..=lead).rev().chain(std::iter::once(0)).chain(1..=trail){
                for i in 0..cycle{let v=((i as f64*std::f64::consts::TAU/cycle as f64).sin()*a[2]as f64/(1u64<<shift)as f64)as i16;samples.push([v,v]);}
            }
        }
        if samples.len()!=total{return Err(stop("wave table size mismatch"));}
        let bytes=samples.iter().flat_map(|p|p.iter().flat_map(|v|v.to_le_bytes())).collect::<Vec<_>>();
        self.history.push(json!({"operation":"source_wave_table","native_args":a,"bytes":bytes.len(),"sha256":sha256(&bytes)}));
        self.waves.insert(a[0],WaveTable{samples,row_len:row});Ok(())
    }
    fn radial(&mut self,id:i32,mode:i32,cx:i32,cy:i32,period:i32)->VmResult<()>{
        if !(0..=1).contains(&mode)||period<0{return Err(stop("radial mode/period outside verified domain"));}
        let b=self.bitmaps.get_mut(&id).ok_or_else(||stop("radial bitmap absent"))?;
        if b.format!=6{return Err(stop("radial bitmap must be format6"));}
        let divisor=if period==0{u32::MAX}else{(period as u32).checked_mul(4).filter(|v|*v!=0).ok_or_else(||stop("radial period overflow"))?};
        for y in 0..b.height{for x in 0..b.width{
            let dx=x as i64-cx as i64;let dy=y as i64-cy as i64;
            let squared=dx.checked_mul(dx).and_then(|v|dy.checked_mul(dy).and_then(|w|v.checked_add(w))).filter(|v|*v<=i32::MAX as i64).ok_or_else(||stop("radial 32bit distance overflow domain unverified"))?;
            let radius=(squared as f64).sqrt();let reciprocal=if squared==0{0.0}else{1.0/radius};
            let mut vx=(dx as f64*32767.0*reciprocal)as i16;let mut vy=(dy as f64*32767.0*reciprocal)as i16;
            if mode==1{std::mem::swap(&mut vx,&mut vy);}
            let phase=((radius*4.0)as u32%divisor)as u16;let at=(y as usize*b.width as usize+x as usize)*6;
            b.pixels[at..at+2].copy_from_slice(&vx.to_le_bytes());b.pixels[at+2..at+4].copy_from_slice(&vy.to_le_bytes());b.pixels[at+4..at+6].copy_from_slice(&phase.to_le_bytes());
        }}b.initialized=true;
        self.history.push(json!({"operation":"source_radial_map","bitmap":id,"mode":mode,"center":[cx,cy],"period":period,"sha256":sha256(&b.pixels)}));Ok(())
    }
    pub fn info(&self,id:i32)->Option<BitmapInfo>{self.bitmaps.get(&id).map(|b|BitmapInfo{
        row_stride:b.width*b.bpp,width:b.width,height:b.height,format:b.format,bytes_per_pixel:b.bpp})}
    pub fn snapshot(&self)->JsonValue{self.snapshot_impl(true)}
    pub fn snapshot_without_frame(&self)->JsonValue{self.snapshot_impl(false)}
    fn snapshot_impl(&self,frame:bool)->JsonValue{json!({"bitmaps":self.bitmaps.iter().map(|(id,b)|json!({"id":id,"size":[b.width,b.height],"format":b.format,"generation":b.generation,"initialized":b.initialized})).collect::<Vec<_>>(),
        "mode":self.mode(),"draw_enabled":self.draw_enabled,"render_control":self.render_control,"pending_error":self.pending_error,
        "ripple":self.ripple.as_ref().map(|o|json!({"bitmap":o.bitmap,"map":o.map,"window":o.window,"wave_slot":o.slot,"strength":o.strength,"phase":o.phase,"flag":o.flag,"bitmap_generation":o.bitmap_generation,"map_generation":o.map_generation,"wave_samples":o.samples.len()})),
        "current":self.current.as_ref().map(|o|json!({"primary":o.primary,"secondary":o.secondary,"source_xy":o.primary_xy,"strength":o.strength,"fieldA8":o.field_a8})),"frame":if frame{self.frame_summary()}else{JsonValue::Null},"resources":self.resources,"history":self.history})}
    fn create(&mut self,id:i32,width:i32,height:i32,format:i32)->VmResult<()> {
        if !(0..0x4000).contains(&id){return Err(stop("invalid bitmap slot"));}
        let old=self.bitmaps.remove(&id);
        if width<=0 || height<=0 || !(0..=7).contains(&format){return Err(stop("invalid bitmap size or format"));}
        let format=if format==7{1}else{format}as u32;
        let bpp=[2u32,4,4,1,4,4,6][format as usize];
        let bytes=(width as usize).checked_mul(height as usize).and_then(|v|v.checked_mul(bpp as usize)).ok_or_else(||stop("bitmap byte count overflow"))?;
        if bytes>64*1024*1024 || self.bitmaps.values().map(|b|b.pixels.len()).sum::<usize>()+bytes>128*1024*1024{return Err(stop("bitmap resource budget"));}
        let generation=if self.preserve_generation && old.is_some(){old.unwrap().generation}else{self.generation=self.generation.checked_add(1).ok_or_else(||stop("bitmap generation overflow"))?;self.generation};
        self.bitmaps.insert(id,Bitmap{width:width as u32,height:height as u32,format,bpp,pixels:vec![0;bytes],
            initialized:false,generation,auxiliary:[-1,-1]});
        Ok(())
    }
    fn fill(&mut self,id:i32,color:i32)->VmResult<()> {
        let b=self.bitmaps.get_mut(&id).ok_or_else(||stop("fill requires registered bitmap"))?;
        if color==0{b.pixels.fill(0);b.initialized=true;return Ok(());}
        let raw=(color as u32).to_le_bytes();
        match b.format {
            0=>{let c=color as u32;let rgb555=(((c>>19)&31)<<10)|(((c>>11)&31)<<5)|((c>>3)&31);for p in b.pixels.chunks_exact_mut(2){p.copy_from_slice(&(rgb555 as u16).to_le_bytes());}b.initialized=true;}
            1=>{for p in b.pixels.chunks_exact_mut(4){p.copy_from_slice(&[raw[0],raw[1],raw[2],0]);}b.initialized=true;}
            2=>{for p in b.pixels.chunks_exact_mut(4){p.copy_from_slice(&raw);}b.initialized=true;}
            3=>{b.pixels.fill(raw[0]);b.initialized=true;}
            4..=6=>{}, // Native nonzero fill leaves these formats untouched.
            _=>return Err(stop("unknown native bitmap format")),
        }
        Ok(())
    }
}
fn stop(message:&str)->VmError{VmError::Runtime(format!("NP_SOURCE_GRAPH_BLOCKED: {message}"))}

pub(super) fn dispatch(call:&mut NativeCallFrame,api:&mut CandidateApi)->Option<VmResult<Value>> {
    if api.wave.as_ref().and_then(|w|w.pending_error.as_ref()).is_some(){return Some(Err(stop("previous source graph procedure failed")));}
    if call.group()==0x90 && matches!(call.id(),0x30|0x32|0x33|0x35) && call.args().first().is_some_and(|v|v.as_i32()==0){
        return Some((||{let id=call.id();let b=call.pop_i32("value")?;let x=if id==0x33{Some(call.pop_i32("x")?)}else{None};let object=call.pop_i32("object")?;call.require_consumed()?;
            if object!=0{return Err(stop("current-object property identity"));}let wave=api.wave.as_mut().unwrap();
            if wave.mode()==0{return Err(stop("current-object property without object"));}
            match id{0x30=>wave.draw_enabled=b,0x32=>{if !(0..=256).contains(&b){return Err(stop("current strength range"));}wave.set_strength(b)?;},
                0x33=>wave.position=[x.unwrap(),b],0x35=>wave.transform_a4=b.wrapping_shl(16),_=>unreachable!()}
            wave.history.push(json!({"operation":"current_property","id":id,"x":x,"value":b}));api.graph_trace.push(format!("Graph90:{id:02X} current x={x:?} value={b}"));Ok(Value::None)})());
    }
    if call.group()==0x92 && matches!(call.id(),1|0x10){
        return Some((||{let id=call.id();let n=if id==1{7}else{5};let mut a=Vec::new();for _ in 0..n{a.push(call.pop_i32("argument")?);}a.reverse();call.require_consumed()?;
            let wave=api.wave.as_mut().unwrap();if id==1{wave.generate_wave(&a)?;}else{wave.radial(a[0],a[1],a[2],a[3],a[4])?;}
            api.graph_trace.push(format!("Graph92:{id:02X} source_args={a:?}"));Ok(Value::None)})());
    }
    if call.group()==0x91 && call.id()==0x1f{
        return Some((||{let source=call.pop_i32("source")?;let target=call.pop_i32("destination")?;call.require_consumed()?;
            if source==target{return Err(stop("self-clone native lifetime unverified"));}
            let wave=api.wave.as_mut().unwrap();let b=wave.bitmaps.get(&source).cloned().ok_or_else(||stop("clone source bitmap absent"))?;
            if !b.initialized{return Err(stop("clone source bitmap uninitialized"));}
            wave.create(target,b.width as i32,b.height as i32,b.format as i32)?;
            let dst=wave.bitmaps.get_mut(&target).unwrap();dst.pixels=b.pixels;dst.initialized=true;dst.auxiliary=b.auxiliary;
            api.graph_trace.push(format!("Graph91:1F clone source={source} destination={target}"));Ok(Value::None)})());
    }
    if call.group()!=0x90 || !matches!(call.id(),0x10|0x11|0x12|0x13|0x17|0x22|0x38|0x43|0x47|0x4c|0x4d){return None;}
    let result=(||->VmResult<Value>{
        let id=call.id();
        match id {
            0x47=>{let mut a=Vec::new();for _ in 0..5{a.push(call.pop_i32("argument")?);}a.reverse();call.require_consumed()?;
                let wave=api.wave.as_mut().unwrap();
                if wave.motions.values().any(|m|m.completion.is_none()){return Err(stop("type8 replacement during live control unverified"));}
                let b=wave.bitmaps.get(&a[0]).ok_or_else(||stop("type8 BG absent"))?;let map=wave.bitmaps.get(&a[1]).ok_or_else(||stop("type8 map absent"))?;
                if !b.initialized||b.format!=1||b.width!=1280||b.height!=720||!map.initialized||map.format!=6||map.width!=1280||map.height!=720{return Err(stop("type8 bitmap/map source dimensions/format mismatch"));}
                if !(0..=256).contains(&a[4]){return Err(stop("type8 strength range"));}
                let bg=b.generation;let mg=map.generation;let samples=wave.wave_window(a[3],0,a[4],a[2])?;
                wave.current=None;wave.position=[0,0];wave.transform_a4=0;
                wave.ripple=Some(Ripple{bitmap:a[0],map:a[1],window:a[2],slot:a[3],strength:a[4],phase:0,flag:0,bitmap_generation:bg,map_generation:mg,samples});
                wave.history.push(json!({"operation":"source_type8_binding","source_args":a}));api.graph_trace.push(format!("Graph90:47 source_type8 args={a:?}"));}
            0x17=>{let expected=call.pop_i32("expected_format")?;let bitmap=call.pop_i32("bitmap")?;call.require_consumed()?;
                let b=api.wave.as_mut().unwrap().bitmaps.get_mut(&bitmap).ok_or_else(||stop("bitmap format validation requires registered bitmap"))?;
                if b.format==2&&expected==1{b.format=1;}
                if b.format as i32!=expected{return Err(stop("bitmap format conversion not implemented"));}
                return Ok(Value::Int(0));}
            0x43=>{
                let mut a=Vec::new();for _ in 0..9{a.push(call.pop_i32("argument")?);}a.reverse();call.require_consumed()?;
                if a[6]!=-1 || ![0,2].contains(&a[7]) || !(0..=256).contains(&a[8]){return Err(stop("BackF only source-verified unmasked parameter0/2 is available"));}
                let wave=api.wave.as_mut().unwrap();
                if wave.motions.values().any(|m|m.completion.is_none()){return Err(stop("current-object reconfiguration during live procedure is unverified"));}
                let primary=wave.bitmaps.get(&a[2]).ok_or_else(||stop("BackF primary is absent"))?;
                if !primary.initialized||primary.format!=1{return Err(stop("BackF primary must be initialized format1"));}
                let pg=primary.generation;
                let sg=if a[5]==0x7fff{None}else{let b=wave.bitmaps.get(&a[5]).ok_or_else(||stop("BackF secondary is absent"))?;
                    if !b.initialized||b.format!=1{return Err(stop("BackF secondary must be initialized format1"));}Some(b.generation)};
                if sg.is_none()&&a[8]!=0{return Err(stop("BackF sentinel blend not source-verified"));}
                wave.current=Some(BackF{primary:a[2],secondary:a[5],primary_xy:[a[0],a[1]],secondary_xy:[a[3],a[4]],primary_generation:pg,secondary_generation:sg,strength:a[8],field_a8:0});
                wave.ripple=None;
                wave.history.push(json!({"operation":"BackF","source_args":a,"mode":4}));
                api.graph_trace.push(format!("Graph90:43 BackF source_args={a:?}"));
            }
            0x4c=>{let control=call.pop_i32("render_control")?;let draw=call.pop_i32("draw_enabled")?;call.require_consumed()?;
                let wave=api.wave.as_mut().unwrap();wave.draw_enabled=draw;wave.render_control=control;api.graph_trace.push(format!("Graph90:4C draw={draw} control={control}"));}
            0x4d=>{call.require_consumed()?;return Ok(Value::Int(api.wave.as_ref().unwrap().mode()));}
            0x38=>{
                let b=call.pop_i32("parameter2")?;let a=call.pop_i32("parameter1")?;let selector=call.pop_i32("selector")?;let object=call.pop_i32("object")?;call.require_consumed()?;
                if object!=0{return Err(stop("unresolved background parameter object"));}
                let wave=api.wave.as_mut().unwrap();
                if wave.ripple.is_some(){match selector{0xff=>wave.ripple.as_mut().unwrap().flag=a,0x100=>wave.phase(a,b)?,2=>wave.set_strength(a)?,_=>return Err(stop("unverified type8 parameter"))}
                    api.graph_trace.push(format!("Graph90:38 type8 selector={selector:X} a={a} b={b}"));return Ok(Value::None);}
                let current=wave.current.as_mut().ok_or_else(||stop("current background absent"))?;
                match selector{0x7fff0000=>{if a!=0{return Err(stop("nonzero A8 presentation not verified"));}current.field_a8=a;},
                    2=>{if !(0..=256).contains(&a){return Err(stop("background strength range"));}current.strength=a;},
                    _=>return Err(stop(&format!("unknown BackF parameter {selector:X} {a} {b}"))),}
                api.graph_trace.push(format!("Graph90:38 current selector={selector:X} a={a} b={b}"));
            }
            0x22=>{
                let scope=call.pop_i32("input_scope")?;let input=call.pop_i32("input_enabled")?;let num=call.pop_i32("numerator")?;
                let rate=call.pop_i32("rate")?;let duration=call.pop_i32("duration")?;let to=call.pop_i32("strength")?;let object=call.pop_i32("object")?;call.require_consumed()?;
                if object!=0 || scope as u32>=0x10000{return Err(stop("background motion identity/range"));}
                let wave=api.wave.as_mut().unwrap();let from=wave.strength().ok_or_else(||stop("opacity control requires current background"))?;
                let mut motion=filter_motion::FilterMotion::opacity(object,api.engine_ms,from,to,duration,rate,num,input!=0)?;
                motion.preserve_pose(wave.position,wave.transform_a4);
                api.next_control_id+=1;let id=api.next_control_id;wave.motions.insert(id,motion);
                api.graph_trace.push(format!("Graph90:22 current control={id} from={from} to={to} duration={duration} rate={rate}/{num}"));
                call.start_graph_control_procedure(object,id);
            }
            0x11=>{
                let format=call.pop_i32("format")?;let height=call.pop_i32("height")?;
                let width=call.pop_i32("width")?;let bitmap=call.pop_i32("bitmap")?;call.require_consumed()?;
                api.wave.as_mut().unwrap().create(bitmap,width,height,format)?;
                api.graph_trace.push(format!("Graph90:11 source_bitmap={bitmap} size={width}x{height} format={format} uninitialized=true"));
            }
            0x12=>{let bitmap=call.pop_i32("bitmap")?;call.require_consumed()?;let existed=api.wave.as_mut().unwrap().bitmaps.remove(&bitmap).is_some();
                api.graph_trace.push(format!("Graph90:12 release_bitmap={bitmap} existed={existed}"));return Ok(Value::Int(i32::from(existed)));}
            0x13=>{let color=call.pop_i32("color")?;let bitmap=call.pop_i32("bitmap")?;call.require_consumed()?;
                api.wave.as_mut().unwrap().fill(bitmap,color)?;api.graph_trace.push(format!("Graph90:13 fill_bitmap={bitmap} color={color}"));}
            0x10=>{
                let name=call.pop_string("name")?;let archive=call.pop_string("archive")?;let bitmap=call.pop_i32("bitmap")?;call.require_consumed()?;
                let manager=api.source_resources.as_ref().ok_or_else(||stop("image resource provider absent"))?;
                let raw=manager.read_decoded_from_archive(&archive,&name).map_err(|e|stop(&format!("image resource: {e}")))?;
                let metadata=ethornell_image::parse_cbg_metadata(&raw).map_err(|e|stop(&format!("CBG metadata: {e}")))?;
                let format=metadata.native_bitmap_format().ok_or_else(||stop("CBG native format unavailable"))?;
                if !matches!(format,1|2){return Err(stop("source CBG pixel format not implemented"));}
                if metadata.version.unwrap_or(0)>=2{return Err(stop("CBGv2 native storage layout not verified for this source"));}
                let native=ethornell_image::decode_cbg_native_buffer(&raw).map_err(|e|stop(&format!("CBG decode: {e}")))?;
                let wave=api.wave.as_mut().unwrap();wave.create(bitmap,metadata.width as i32,metadata.height as i32,format)?;
                let b=wave.bitmaps.get_mut(&bitmap).unwrap();
                if native.len()!=16+b.pixels.len(){return Err(stop("CBG native pixel length mismatch"));}
                b.pixels.copy_from_slice(&native[16..]);
                b.initialized=true;b.auxiliary=metadata.embedded_point().unwrap_or([-1,-1]);
                wave.resources.push(json!({"archive":archive,"name":name,"raw_sha256":sha256(&raw),"pixels_sha256":sha256(&b.pixels),"bitmap":bitmap,"format":format,"size":[b.width,b.height],"generation":b.generation}));
                api.graph_trace.push(format!("Graph90:10 decoded_source_bitmap={bitmap} archive={archive} name={name}"));
                // The actual read/decode has completed. Source waiting retains
                // its VM-owned procedure boundary; no fabricated pending data.
                call.complete_procedure(ethornell_vm::native_call::NativeProcedureClass::LoadBitmap,0);
            }
            _=>unreachable!(),
        }
        Ok(Value::None)
    })();
    Some(result)
}
