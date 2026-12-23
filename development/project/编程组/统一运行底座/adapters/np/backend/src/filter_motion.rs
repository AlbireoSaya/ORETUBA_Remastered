//! Target1.539 filter-bound CProcCtrlDspObj, curve0. The elapsed-time,
//! update-deadline and completion-count organization reuses the existing
//! ethornell-app animation.rs implementation; target field accesses and integer
//! samples are independently checked against PE428B80 by the S2906 guest.
use super::*;
#[derive(Debug)]
pub(super) struct FilterMotion {
    pub object:i32, pub start:u64, pub last_poll:u64,
    from:[i32;4], to:[i32;4], duration:u64, numerator:i32,
    interval:u64, deadline:u64, updates:u32,
    pub input_enabled:bool, pub force:bool, pub completion:Option<[i32;2]>,
}
impl FilterMotion {
    pub fn begin(call:&mut NativeCallFrame,api:&mut CandidateApi)->VmResult<Value>{
        let scope=call.pop_i32("input_scope")?;
        let input=call.pop_i32("input_enabled")?;
        let numerator=call.pop_i32("rate_numerator")?;
        let denominator=call.pop_i32("rate")?;
        let duration=call.pop_i32("duration")?;
        let fixed=call.pop_i32("fixed_parameter")?;
        let alpha_curve=call.pop_i32("alpha_curve")?;
        let alpha=call.pop_i32("strength")?;
        let curve=call.pop_i32("position_curve")?;
        let y=call.pop_i32("y")?;let x=call.pop_i32("x")?;
        let object=call.pop_i32("object")?;call.require_consumed()?;
        if scope as u32>=0x10000 || !(-1..=256).contains(&fixed) || !(0..=256).contains(&alpha)
            || denominator<=0 || numerator<0 || duration<0 || curve!=0 || alpha_curve!=0 {
            return Err(VmError::Runtime("NP_TYPED_STOP: filter90:28 requires target-verified curve0, nonnegative timing and validated native ranges".into()));
        }
        let o=api.filters.get_mut(&object).ok_or_else(||VmError::Runtime("NP_TYPED_STOP: motion object is not a live source filter".into()))?;
        // Native414550 reads the unsigned high WORD of fieldA4.
        let fixed_from=((o.transform_a4 as u32>>16)&0xffff) as i32;
        let from=[o.position24_28[0],o.position24_28[1],o.strength9c,fixed_from<<16];
        let to=[x,y,alpha,if fixed<0 {fixed_from<<16}else{fixed<<16}];
        o.display_state_value=Some(1);
        api.next_control_id+=1;let id=api.next_control_id;
        let interval=(1000i64*numerator as i64/denominator as i64) as u64;
        api.filter_motions.insert(id,Self{object,start:api.engine_ms,last_poll:api.engine_ms,from,to,duration:(duration as u64).max(1),numerator,
            interval,deadline:interval,updates:0,input_enabled:input!=0,force:false,completion:None});
        api.graph_trace.push(format!("Graph90:28 control={id} source_filter=0x{:08X} from={from:?} to={to:?} duration={} update={numerator}/{denominator} input={input}:{scope}",object as u32,duration.max(1)));
        call.start_graph_control_procedure(object,id);Ok(Value::None)
    }
    fn progress(&self)->i32 {(self.updates as i32).wrapping_mul(1000)/(self.duration as i32)}
    pub fn cancel(&mut self){self.completion=Some([self.progress(),-1]);}
    pub fn poll(&mut self,now:u64,o:&mut FilterObject)->bool{
        let(active,values)=self.sample(now);
        if let Some(values)=values{o.position24_28=[values[0],values[1]];o.strength9c=values[2];o.transform_a4=values[3];}
        active
    }
    /// Same native CProc, using an actual current-background object rather
    /// than manufacturing a filter handle for it (native4286E0 oracle).
    pub fn opacity(object:i32,start:u64,from:i32,to:i32,duration:i32,rate:i32,numerator:i32,input:bool)->VmResult<Self>{
        if !(0..=256).contains(&to)||rate<=0||numerator<0||duration<0{return Err(VmError::Runtime("NP_SOURCE_GRAPH_BLOCKED: opacity motion ranges".into()));}
        let interval=(1000i64*numerator as i64/rate as i64)as u64;
        Ok(Self{object,start,last_poll:start,from:[0,0,from,0],to:[0,0,to,0],duration:(duration as u64).max(1),numerator,
            interval,deadline:interval,updates:0,input_enabled:input,force:false,completion:None})
    }
    pub fn preserve_pose(&mut self,position:[i32;2],fixed:i32){
        for i in 0..2{self.from[i]=position[i];self.to[i]=position[i];}
        let native_fixed=((fixed as u32>>16)<<16)as i32;self.from[3]=native_fixed;self.to[3]=native_fixed;
    }
    pub fn sample(&mut self,now:u64)->(bool,Option<[i32;4]>){
        if self.completion.is_some(){return(false,None);}
        let delta=now.saturating_sub(self.last_poll);self.last_poll=now;
        if delta==0 && !self.force{return(true,None);}
        let wall=now.saturating_sub(self.start);
        let sampled=if self.force {self.duration}else if self.numerator!=0 {
            let v=wall.min(self.deadline);self.deadline=v.saturating_add(self.interval);v.min(self.duration)
        }else{wall.min(self.duration)};
        self.updates=self.updates.wrapping_add(1);
        let weight=(((sampled as u128)<<24)/(self.duration as u128))/256;
        let mut values=[0i32;4];
        for i in 0..3 {values[i]=if sampled==self.duration {self.to[i]}else{
            self.from[i].wrapping_add((((self.to[i] as i64-self.from[i] as i64)*weight as i64)>>16) as i32)};}
        values[3]=if sampled==self.duration {self.to[3]}else{
            self.from[3].wrapping_add(((self.to[3] as i64-self.from[3] as i64)*sampled as i64/self.duration as i64) as i32)};
        if sampled==self.duration {self.completion=Some([self.progress(),if self.force{1}else{0}]);(false,Some(values))}else{(true,Some(values))}
    }
}

/// Compare the candidate API to a separately captured native PE oracle. The
/// host supplies an explicitly pinned local guest receipt; it is never a
/// fallback implementation for production calls.
pub(super) fn probe(args:&[String])->Result<(),String>{
    let path=PathBuf::from(arg_value(args,"--oracle")?);let bytes=fs::read(path).map_err(|e|e.to_string())?;
    if sha256(&bytes)!=arg_value(args,"--oracle-sha256")?{return Err("native oracle pin mismatch".into());}
    let oracle:JsonValue=serde_json::from_slice(&bytes).map_err(|e|e.to_string())?;
    if oracle["schema"]!="np.filter-completion-target1539-guest/1" || oracle["all_pass"]!=true{return Err("native completion oracle is not a passing target receipt".into());}
    let opcode=ethornell_vm::NativeOpcode{group:0x90,id:0x28};let mut rows=Vec::new();
    for expected in oracle["rows"].as_array().ok_or("native rows absent")? {
        let mut api=CandidateApi::default();
        let mut alloc=NativeCallFrame::new(ethornell_vm::NativeOpcode{group:0x90,id:0x60},vec![]);
        let handle=api.call_graph(&mut alloc).map_err(|e|format!("{e:?}"))?.as_i32();
        if expected.get("getter").is_some(){
            let strength=expected["strength9c"].as_i64().ok_or("getter strength")? as i32;
            api.filters.get_mut(&handle).unwrap().strength9c=strength;
            let value=api.query_graph91_object_property(handle,2,0).map_err(|e|e.to_string())?;
            rows.push(json!({"getter2":strength,"actual":value,"pass":value==vec![expected["actual"].as_i64().unwrap() as i32]}));continue;
        }
        api.filters.get_mut(&handle).unwrap().strength9c=256;
        let input=expected["input_enabled"].as_i64().unwrap() as i32;
        let mut call=NativeCallFrame::new(opcode,vec![Value::Int(handle),Value::Int(0),Value::Int(0),Value::Int(0),Value::Int(0),Value::Int(0),Value::Int(0),Value::Int(1000),Value::Int(250),Value::Int(0),Value::Int(input),Value::Int(0x710)]);
        api.call_graph(&mut call).map_err(|e|format!("{e:?}"))?;let id=api.next_control_id;
        if expected["base_cancel"]==true{api.cancel_native_graph_control_procedure(opcode,handle,id);}
        if let Some(cb)=expected["callback"].as_array(){
            if cb[0]==1{api.request_native_graph_control_stop(opcode,handle,id,cb[1].as_i64().unwrap() as i32);}
        }
        let mut timeline=Vec::new();let mut pass=true;
        for native in expected["timeline"].as_array().ok_or("native timeline absent")? {
            api.engine_ms=native["clock"].as_u64().unwrap();
            let active=api.poll_native_graph_control_procedure(opcode,handle,id);
            let strength=api.filters[&handle].strength9c;
            let updates=api.filter_motions[&id].updates;
            let outputs=if active {Vec::new()}else{api.take_native_graph_control_procedure_completion(opcode,handle,id).to_vec()};
            let same=!active==(native["done"]==1) && strength as i64==native["strength"].as_i64().unwrap()
                && updates as u64==native["updates"].as_u64().unwrap() && json!(outputs)==native["outputs"];
            pass &=same;timeline.push(json!({"clock":api.engine_ms,"strength":strength,"updates":updates,"outputs":outputs,"pass":same}));
        }
        rows.push(json!({"case":expected["case"],"timeline":timeline,"pass":pass}));
    }
    let passed=rows.iter().all(|r|r["pass"]==true);
    println!("{}",serde_json::to_string(&json!({"schema":"np.candidate-vs-native-completion/1","native_oracle_sha256":sha256(&bytes),"rows":rows,"all_pass":passed})).map_err(|e|e.to_string())?);
    if passed{Ok(())}else{Err("candidate differs from native completion oracle".into())}
}
