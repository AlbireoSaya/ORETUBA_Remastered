#![recursion_limit = "256"]

use std::collections::{BTreeMap, HashMap};
use std::fs::{self, File};
use std::path::{Path, PathBuf};
use std::sync::Arc;

use ethornell_archive::ResourceManager;
use ethornell_script::{
    BpInstruction, BpInstructionBytes, BpOpcode, BpOperand, BpProgram, parse_bp_program,
};
use ethornell_vm::{
    GraphApi, NativeCallFrame, SoundApi, SysApi, Value, Vm, VmError, VmResult, VmRunOptions,
    VmStopReason,
};
use sha2::{Digest, Sha256};
use serde_json::{Value as JsonValue, json};

mod retained_session;
mod filter_motion;
mod wave_graph;
mod wave_raster;

const ROOT: &str = r"E:\ZCode Workspace\Galgame";
const GAME_ROOT: &str = r"E:\ZCode Workspace\Galgame\工程\涅布＊普拉斯\游戏本体";
const ARCHIVE_PATH: &str = r"E:\ZCode Workspace\Galgame\工程\涅布＊普拉斯\游戏本体\sysprg.arc";
const ARCHIVE_BYTES: usize = 211_368;
const ARCHIVE_SHA256: &str = "9d3a3ef7c7671ea316f7f063378bd8b416012646be02afd7b6135246d7d11a79";
const DRIVER: &str = "sysprg.arc:scrdrv._bp";
const DRIVER_BYTES: usize = 23_584;
const DRIVER_SHA256: &str = "a1006c703813ebee8706147f559cfc1c7ee53ecbbdb4a2ba2f5f9fea0c65ca1b";
const SCRCTRL: &str = "sysprg.arc:scrctrl._bp";
const SCRCTRL_BYTES: usize = 11_408;
const SCRCTRL_SHA256: &str = "cc3f4465f921c9acfb5215549bef0d0bb78975f5c8a6263f76cf0d1b3501fa70";
const SCRMSG: &str = "sysprg.arc:scrmsg._bp";
const SCRMSG_BYTES: usize = 19_632;
const SCRMSG_SHA256: &str = "cb576a0e04b398d11a905ae7d130df57b3681b12fc5521b5c0c60cc56deb1f3b";
const SCRSLCT2: &str = "sysprg.arc:scrslct2._bp";
const SCRSLCT2_BYTES: usize = 26_528;
const SCRSLCT2_SHA256: &str = "41b9f1600874ddc77f6eae845339857e6f207d1beab82bbf703327fe2c1f3a4f";
const SCRGRP1: &str = "sysprg.arc:scrgrp1._bp";
const SCRGRP1_BYTES: usize = 25_440;
const SCRGRP1_SHA256: &str = "f650dffdc2ea810f5ddad28a978dc448a8a4ae6b78b17518911c29fca13962b5";
const EVENT_PATH: &str = r"E:\ZCode Workspace\Galgame\工程\涅布＊普拉斯\解包\data01100.arc\a01_a0";
const EVENT_BYTES: usize = 5_438;
const EVENT_SHA256: &str = "dfe40042656295ab5fe66c80259b5cebc94cc68daa8c3ec9d90abe576ecba7bc";
const EVENT_SPAN_START: usize = 0xCC;
const EVENT_SPAN_END: usize = 0x108;
const EVENT_SPAN_SHA256: &str = "ab4fc4c7f8b0284a4a00dd67dee2f5f6a51f39f5a6faa7f2ab18d1a96beccd17";
const EVENT_SOURCE_ID: &str = "np_a01_a0_0000CC_drawfilm";
const FADESS_SOURCE_ID: &str = "np-bgi-1539-asuka-source-v1_np_fadess_00007c";
const FADESS_SOURCE_SHA256: &str = "01e07b4176a52a27b19b2fc2d7b37a85ec26377024f68e60740a47b9652f451e";
const FRAMEWORK_SHA256: &str = "bd36809703ad4ff4aeef5fdbca87e0e0c113509541051cd40c0a79fb3427e8e9";
const ROOT_SOURCE_SHA256: &str = "dfe40042656295ab5fe66c80259b5cebc94cc68daa8c3ec9d90abe576ecba7bc";
const DRAWFILM_EVENT_ID: &str = "np_a01_a0_0000CC_drawfilm";
const SLOT_16E: usize = SLOT_TABLE + 0x16E * 4;
const GLOBAL_EXPONENT: i32 = 6;
const GLOBAL_SIZE: usize = 0x1000 << GLOBAL_EXPONENT;
const GLOBAL_REQUIRED_END: usize = 0x169D0 + 0x14EC4;
const SLOT_TABLE: usize = 0x13E80;
const SLOT_151: usize = SLOT_TABLE + 0x151 * 4;
const SLOT_380: usize = SLOT_TABLE + 0x380 * 4;
const CALLBACK_14E84: usize = 0x14E84;
const SCRCTRL_14EFC: usize = 0x14EFC;
const SCRCTRL_14F04: usize = 0x14F04;
const RING_DEPTH: usize = 0x169D0 + 0x254;
const RING_CELL0: usize = 0x169D0 + 0x25C;
const MAX_VM_STEPS: usize = 30_000;
const DRIVER_NAME: &str = "thread2382-retained-session-host";
const CORE_COMMIT: &str = "3ee43dab43854e2f9c614dd1d26213e17911d877";

#[derive(Clone, Debug)]
struct FilterObject {
    handle: i32,
    target_class: &'static str,
    target_native_size: usize,
    allocated_and_registered: bool,
    raw_config: Option<FilterConfig>,
    display_state_value: Option<i32>,
    // Target 1.539 CDspObj fields, independently checked by native guest.
    position24_28: [i32; 2],
    strength9c: i32,
    override_a0: i32,
    transform_a4: i32,
}

#[derive(Clone, Debug)]
struct FilterConfig {
    color_or_value: i32,
    second_value: i32,
    fourth_sentinel: i32,
    fifth_reserved: i32,
    cached_filter_value: i32,
    priority: i32,
}

#[derive(Default)]
struct CandidateApi {
    filters: BTreeMap<i32, FilterObject>,
    graph_trace: Vec<String>,
    allocated_slots: [bool; 8],
    // S2906: exact, read-only BP programs supplied by the source owner.
    source_programs: BTreeMap<String, BpProgram>,
    program_load_trace: Vec<String>,
    render_dirty: bool,
    render_force: bool,
    engine_ms:u64,
    next_control_id:u64,
    filter_motions:BTreeMap<u64,filter_motion::FilterMotion>,
    source_resources:Option<ResourceManager>,
    wave:Option<wave_graph::WaveGraph>,
}

fn value_summary(value: &Value) -> String {
    match value {
        Value::Int(v) => format!("Int({v})"),
        Value::Ptr(v) => format!("Ptr(0x{v:08X})"),
        Value::Str(v) => format!("Str({v:?})"),
        Value::Func { program_index, offset } => {
            format!("Func(program#{program_index},0x{offset:08X})")
        }
        Value::Program(program) => format!(
            "Program({})",
            program.script_name.as_deref().unwrap_or("<anonymous>")
        ),
        Value::None => "None".into(),
    }
}

fn values_summary(values: &[Value]) -> String {
    format!(
        "[{}]",
        values.iter().map(value_summary).collect::<Vec<_>>().join(",")
    )
}

impl SysApi for CandidateApi {
    fn primary_resource_root(&mut self)->Option<String>{self.source_resources.as_ref().map(|_|format!("{GAME_ROOT}\\"))}
    fn load_file_bytes(&mut self,archive:&str,file:&str)->Option<Vec<u8>>{
        if archive.is_empty(){return None;}
        let manager=self.source_resources.as_ref()?;
        let entry=manager.find_in_archive(archive,file)?;
        manager.read_by_entry_raw(&entry).ok()
    }
    fn file_exists(&mut self,archive:&str,file:&str)->bool{
        !archive.is_empty() && self.source_resources.as_ref().is_some_and(|m|m.find_in_archive(archive,file).is_some())
    }
    fn register_composite_archive(&mut self,name:&str,members:&[String]){
        if let Some(manager)=self.source_resources.as_ref(){manager.register_composite_archive(name,members.to_vec());}
    }
    fn load_program(&mut self, archive: &str, file: &str) -> Option<BpProgram> {
        let key = format!("{}:{}", archive.to_ascii_lowercase(), file.to_ascii_lowercase());
        let found = self.source_programs.get(&key).cloned();
        self.program_load_trace.push(format!("{key}:{}", found.is_some()));
        found
    }
    fn call_sys(&mut self, call: &mut NativeCallFrame) -> VmResult<Value> {
        Err(VmError::Runtime(format!(
            "FIXTURE_TYPED_STOP: unsupported SysApi 0x{:02X}:0x{:02X}",
            call.group(),
            call.id()
        )))
    }
}

impl GraphApi for CandidateApi {
    fn query_bitmap_info(&mut self,bitmap:i32)->Option<ethornell_vm::BitmapInfo>{self.wave.as_ref()?.info(bitmap)}
    fn query_bitmap_auxiliary_pair(&mut self,bitmap:i32)->Option<[i32;2]>{self.wave.as_ref()?.bitmaps.get(&bitmap).map(|b|b.auxiliary)}
    fn read_bitmap_pixels(&mut self,bitmap:i32,capacity:usize)->Option<Vec<u8>>{
        let b=self.wave.as_ref()?.bitmaps.get(&bitmap)?;
        (b.initialized && capacity>=b.pixels.len()).then(||b.pixels.clone())
    }
    fn query_graph91_object_property(&self,object:i32,parameter:i32,_input:i32)->Result<Vec<i32>,i32>{
    if object==0{if let Some(wave)=self.wave.as_ref(){return match parameter{0=>Ok(wave.position.to_vec()),2=>wave.strength().map(|v|vec![v]).ok_or(255),_=>Err(5)};}}
        let o=self.filters.get(&object).ok_or(255)?;
        // Target1.539 getter4147C0 is vtable+58 (not1.622's +60).
        // Selector2 calls virtual+48/4144A0 and writes the raw strength9C.
        if parameter==2 {Ok(vec![o.strength9c])}else{Err(5)}
    }
    fn poll_native_graph_control_procedure(&mut self,_opcode:ethornell_vm::NativeOpcode,object:i32,id:u64)->bool{
        if let Some(wave)=self.wave.as_mut(){if let Some(m)=wave.motions.get_mut(&id){
            if m.object!=object{return false;}let(active,sample)=m.sample(self.engine_ms);
            if let Some(values)=sample{if let Err(e)=wave.set_strength(values[2]){wave.pending_error=Some(format!("{e:?}"));if let Some(m)=wave.motions.get_mut(&id){m.cancel();}return false;}
                wave.position=[values[0],values[1]];wave.transform_a4=values[3];
                wave.history.push(json!({"operation":"opacity_sample","clock":self.engine_ms,"strength":values[2],"active":active}));self.render_dirty=true;}
            return active;
        }}
        let Some(m)=self.filter_motions.get_mut(&id)else{return false;};
        if m.object!=object{return false;}
        let Some(o)=self.filters.get_mut(&object)else{m.cancel();return false;};
        let active=m.poll(self.engine_ms,o);self.render_dirty=true;
        if !active {self.graph_trace.push(format!("Graph90:28 completed control={id} values={:?}",m.completion));}
        active
    }
    fn take_native_graph_control_procedure_completion(&mut self,_opcode:ethornell_vm::NativeOpcode,_object:i32,id:u64)->[i32;2]{
        if let Some(wave)=self.wave.as_mut(){if let Some(m)=wave.motions.remove(&id){return m.completion.unwrap_or([0,-1]);}}
        self.filter_motions.remove(&id).and_then(|m|m.completion).unwrap_or([0,-1])
    }
    fn request_native_graph_control_stop(&mut self,_opcode:ethornell_vm::NativeOpcode,_object:i32,id:u64,payload:i32){
        if let Some(wave)=self.wave.as_mut(){if let Some(m)=wave.motions.get_mut(&id){if payload!=0||m.input_enabled{m.force=true;}return;}}
        if let Some(m)=self.filter_motions.get_mut(&id){if payload!=0 || m.input_enabled {m.force=true;}}
    }
    fn cancel_native_graph_control_procedure(&mut self,_opcode:ethornell_vm::NativeOpcode,_object:i32,id:u64){
        if let Some(wave)=self.wave.as_mut(){if let Some(m)=wave.motions.get_mut(&id){m.cancel();return;}}
        if let Some(m)=self.filter_motions.get_mut(&id){m.cancel();}
    }
    fn call_graph(&mut self, call: &mut NativeCallFrame) -> VmResult<Value> {
        if self.wave.is_some(){if let Some(result)=wave_graph::dispatch(call,self){return result;}}
        match (call.group(), call.id()) {
            (0x90,0x28)=>filter_motion::FilterMotion::begin(call,self),
            (0x90, 0x00) => {
                let force=call.pop_i32("force_redraw")?;call.require_consumed()?;
                // PE45BEB0 ->449C70: latch a pending render, OR the force bit.
                self.render_force=if self.render_dirty {self.render_force || force!=0}else{force!=0};
                self.render_dirty=true;
                self.graph_trace.push(format!("Graph90:00 render_dirty=true force={}",self.render_force));
                Ok(Value::None)
            }
            (0x90, id @ (0x30 | 0x32 | 0x33 | 0x35)) => {
                let b=call.pop_i32("property_value")?;
                let a=if id==0x33 {Some(call.pop_i32("position_x")?)}else{None};
                let handle=call.pop_i32("filter_handle")?;call.require_consumed()?;
                let object=self.filters.get_mut(&handle).ok_or_else(||VmError::Runtime("NP_TYPED_STOP: object property requires live source filter".into()))?;
                match id {
                    0x30=>object.display_state_value=Some(b),
                    0x32=>object.strength9c=b,
                    0x33=>object.position24_28=[a.unwrap(),b],
                    0x35=>object.transform_a4=b.wrapping_shl(16),
                    _=>unreachable!(),
                }
                self.graph_trace.push(format!("Graph90:{id:02X} source_filter=0x{:08X} a={a:?} b={b}",handle as u32));
                Ok(Value::None)
            }
            (0x90, 0x61) => {
                let handle = call.pop_i32("filter_handle")?;
                call.require_consumed()?;
                let slot = (handle as u32 & 0x00ff_ffff) as usize;
                if (handle as u32 & 0xff00_0000) != 0x9000_0000 || slot >= 8
                    || !self.allocated_slots[slot] || !self.filters.contains_key(&handle) {
                    return Err(VmError::Runtime("NP_TYPED_STOP: filter release requires a live source-owned handle".into()));
                }
                // Target 1.539 PE 435C20/435BE0: unregister exactly this slot,
                // destroy once, decrement the registry count. The guest oracle
                // independently checks tags, 0..7, double-release and active state.
                self.filters.remove(&handle);
                self.allocated_slots[slot] = false;
                self.graph_trace.push(format!("Graph90:61 released_source_filter handle=0x{:08X} slot={slot}", handle as u32));
                Ok(Value::None)
            }
            (0x90, 0x60) => {
                call.require_consumed()?;
                let slot = self
                    .allocated_slots
                    .iter()
                    .position(|used| !used)
                    .ok_or_else(|| VmError::Runtime("FIXTURE_TYPED_STOP: Graph90:60 exhausted eight filter slots".into()))?;
                self.allocated_slots[slot] = true;
                let handle = (0x9000_0000u32 | slot as u32) as i32;
                self.filters.insert(
                    handle,
                    FilterObject {
                        handle,
                        target_class: "NavelPlus-1.539-filter-candidate",
                        target_native_size: 0x138,
                        allocated_and_registered: true,
                        raw_config: None,
                        display_state_value: None,
                        position24_28:[0,0], strength9c:0, override_a0:0, transform_a4:0,
                    },
                );
                self.graph_trace.push(format!(
                    "Graph90:60 allocated_target_tagged_filter handle=0x{:08X} slot={} target_size=0x138 registered=true",
                    handle as u32, slot
                ));
                Ok(Value::Int(handle))
            }
            (0x90, 0x66) => {
                let priority = call.pop_i32("priority")?;
                let cached_filter_value = call.pop_i32("cached_filter_value")?;
                let fifth_reserved = call.pop_i32("reserved")?;
                let fourth_sentinel = call.pop_i32("helper_sentinel")?;
                let second_value = call.pop_i32("second_value")?;
                let color_or_value = call.pop_i32("color_or_value")?;
                let handle = call.pop_i32("filter_handle")?;
                call.require_consumed()?;
                let Some(object) = self.filters.get_mut(&handle) else {
                    return Err(VmError::Runtime(format!(
                        "FIXTURE_TYPED_STOP: Graph90:66 invalid candidate filter handle 0x{:08X}",
                        handle as u32
                    )));
                };
                if !object.allocated_and_registered
                    || object.target_class != "NavelPlus-1.539-filter-candidate"
                    || (handle as u32) & 0xFF00_0000 != 0x9000_0000
                    || !(0..8).contains(&((handle as u32) & 0x00FF_FFFF))
                    || fourth_sentinel != -1
                    || fifth_reserved != 0
                    || priority != 0x4C0
                {
                    return Err(VmError::Runtime(
                        "FIXTURE_TYPED_STOP: Graph90:66 frame did not match pinned target contract".into(),
                    ));
                }
                let config = FilterConfig {
                    color_or_value,
                    second_value,
                    fourth_sentinel,
                    fifth_reserved,
                    cached_filter_value,
                    priority,
                };
                self.graph_trace.push(format!(
                    "Graph90:66 handle=0x{:08X} bottom_to_top=[{}, {}, {}, {}, {}, {}, {}] native_pop=[{}, {}, {}, {}, {}, {}, {}] result=none",
                    handle as u32,
                    value_summary(&Value::Int(handle)),
                    color_or_value,
                    second_value,
                    fourth_sentinel,
                    fifth_reserved,
                    cached_filter_value,
                    priority,
                    priority,
                    cached_filter_value,
                    fifth_reserved,
                    fourth_sentinel,
                    second_value,
                    color_or_value,
                    handle
                ));
                object.raw_config = Some(config);
                object.strength9c=cached_filter_value;
                Ok(Value::None)
            }
            (0x90, 0x64) => {
                let enabled = call.pop_i32("display_state")?;
                let handle = call.pop_i32("filter_handle")?;
                call.require_consumed()?;
                let Some(object) = self.filters.get_mut(&handle) else {
                    return Err(VmError::Runtime(format!(
                        "FIXTURE_TYPED_STOP: Graph90:64 invalid candidate filter handle 0x{:08X}",
                        handle as u32
                    )));
                };
                if !object.allocated_and_registered
                    || (handle as u32) & 0xFF00_0000 != 0x9000_0000
                {
                    return Err(VmError::Runtime(
                        "FIXTURE_TYPED_STOP: Graph90:64 rejected unregistered/wrong-tag filter".into(),
                    ));
                }
                object.display_state_value = Some(enabled);
                self.graph_trace.push(format!(
                    "Graph90:64 handle=0x{:08X} display_state_value={} result=none",
                    handle as u32, enabled
                ));
                Ok(Value::None)
            }
            _ => Err(VmError::Runtime(format!(
                "FIXTURE_TYPED_STOP: unsupported GraphApi 0x{:02X}:0x{:02X}",
                call.group(),
                call.id()
            ))),
        }
    }
}

impl SoundApi for CandidateApi {
    fn call_sound(&mut self, call: &mut NativeCallFrame) -> VmResult<Value> {
        Err(VmError::Runtime(format!(
            "FIXTURE_TYPED_STOP: unexpected sound dispatch 0x{:02X}:0x{:02X}",
            call.group(),
            call.id()
        )))
    }
}

fn instruction(offset: u64, code: u8, name: &'static str, raw: Vec<u8>, operands: Vec<BpOperand>) -> BpInstruction {
    BpInstruction {
        offset,
        opcode: BpOpcode::Known { code, name },
        operands: operands.into_boxed_slice(),
        known_call: None,
        raw: BpInstructionBytes::from(raw),
        warning: None,
    }
}

fn host_trampoline() -> BpProgram {
    let code = vec![
        instruction(0x10, 0x02, "push_dword", vec![0x02, GLOBAL_EXPONENT as u8, 0, 0, 0], vec![BpOperand::U32(GLOBAL_EXPONENT as u32)]),
        instruction(0x15, 0x80, "sys1", vec![0x80, 0x70], vec![BpOperand::U8(0x70)]),
        instruction(0x17, 0x16, "call", vec![0x16], vec![]),
        instruction(0x18, 0x16, "call", vec![0x16], vec![]),
        instruction(0x19, 0x16, "call", vec![0x16], vec![]),
        instruction(0x1A, 0x16, "call", vec![0x16], vec![]),
        instruction(0x1B, 0x02, "push_dword", vec![0x02, 0x80, 0x4C, 0x01, 0x00], vec![BpOperand::U32(SLOT_380 as u32)]),
        instruction(0x20, 0x08, "load", vec![0x08, 0x02], vec![BpOperand::U8(2)]),
        instruction(0x22, 0x16, "call", vec![0x16], vec![]),
        instruction(0x23, 0x17, "ret", vec![0x17], vec![]),
    ];
    let labels = HashMap::from([
        (0x10, 0),
        (0x15, 1),
        (0x17, 2),
        (0x18, 3),
        (0x19, 4),
        (0x1A, 5),
        (0x1B, 6),
        (0x20, 7),
        (0x22, 8),
        (0x23, 9),
    ]);
    BpProgram {
        script_name: Some(DRIVER_NAME.into()),
        functions: Arc::new(Vec::new()),
        strings: Arc::new(Vec::new()),
        instructions: Arc::new(code),
        labels: Arc::new(labels),
        warnings: Vec::new(),
        module_size: 0x14,
        code: Arc::new(Vec::new()),
    }
}

fn retained_host_trampoline() -> BpProgram {
    let code = vec![
        instruction(0x10, 0x02, "push_dword", vec![0x02, GLOBAL_EXPONENT as u8, 0, 0, 0], vec![BpOperand::U32(GLOBAL_EXPONENT as u32)]),
        instruction(0x15, 0x80, "sys1", vec![0x80, 0x70], vec![BpOperand::U8(0x70)]),
        instruction(0x17, 0x16, "call", vec![0x16], vec![]),
        instruction(0x18, 0x16, "call", vec![0x16], vec![]),
        instruction(0x19, 0x16, "call", vec![0x16], vec![]),
        instruction(0x1A, 0x16, "call", vec![0x16], vec![]),
        instruction(0x1B, 0x16, "call", vec![0x16], vec![]),
        instruction(0x1C, 0x17, "ret", vec![0x17], vec![]),
        instruction(0x20, 0x02, "push_dword", vec![0x02, (SLOT_16E & 0xFF) as u8, ((SLOT_16E >> 8) & 0xFF) as u8, ((SLOT_16E >> 16) & 0xFF) as u8, ((SLOT_16E >> 24) & 0xFF) as u8], vec![BpOperand::U32(SLOT_16E as u32)]),
        instruction(0x25, 0x08, "load", vec![0x08, 0x02], vec![BpOperand::U8(2)]),
        instruction(0x27, 0x16, "call", vec![0x16], vec![]),
        instruction(0x28, 0x17, "ret", vec![0x17], vec![]),
        instruction(0x30, 0x02, "push_dword", vec![0x02, (SLOT_380 & 0xFF) as u8, ((SLOT_380 >> 8) & 0xFF) as u8, ((SLOT_380 >> 16) & 0xFF) as u8, ((SLOT_380 >> 24) & 0xFF) as u8], vec![BpOperand::U32(SLOT_380 as u32)]),
        instruction(0x35, 0x08, "load", vec![0x08, 0x02], vec![BpOperand::U8(2)]),
        instruction(0x37, 0x16, "call", vec![0x16], vec![]),
        instruction(0x38, 0x17, "ret", vec![0x17], vec![]),
    ];
    let labels = HashMap::from([
        (0x10, 0), (0x15, 1), (0x17, 2), (0x18, 3), (0x19, 4), (0x1A, 5), (0x1B, 6),
        (0x1C, 7), (0x20, 8), (0x25, 9), (0x27, 10), (0x28, 11), (0x30, 12), (0x35, 13),
        (0x37, 14), (0x38, 15),
    ]);
    BpProgram {
        script_name: Some(DRIVER_NAME.into()),
        functions: Arc::new(Vec::new()),
        strings: Arc::new(Vec::new()),
        instructions: Arc::new(code),
        labels: Arc::new(labels),
        warnings: Vec::new(),
        // Reserve the complete host service dispatch area before any original
        // BP module is loaded. Growing it afterwards overlaps those modules'
        // target code regions and corrupts absolute return-address resolution.
        module_size: 0x100,
        code: Arc::new(Vec::new()),
    }
}

fn sha256(bytes: &[u8]) -> String {
    Sha256::digest(bytes).iter().map(|b| format!("{b:02x}")).collect()
}

fn sha256_file(path: &Path) -> Result<String, String> {
    let bytes = fs::read(path).map_err(|e| format!("read {}: {e}", path.display()))?;
    Ok(sha256(&bytes))
}

fn arg_value(args: &[String], name: &str) -> Result<String, String> {
    let pos = args.iter().position(|arg| arg == name).ok_or_else(|| format!("missing {name}"))?;
    args.get(pos + 1).cloned().ok_or_else(|| format!("missing value for {name}"))
}

fn load_member(
    manager: &ResourceManager,
    name: &str,
    expected_bytes: usize,
    expected_sha: &str,
) -> Result<BpProgram, String> {
    let bytes = manager
        .read_decoded_from_archive("sysprg.arc", name)
        .map_err(|e| format!("read sysprg.arc:{name}: {e}"))?;
    if bytes.len() != expected_bytes || sha256(&bytes) != expected_sha {
        return Err(format!(
            "archive member pin mismatch {} bytes={} sha={}",
            name,
            bytes.len(),
            sha256(&bytes)
        ));
    }
    Ok(parse_bp_program(Some(format!("sysprg.arc:{name}")), &bytes))
}

fn u32_at(memory: &[u8], address: usize) -> Result<u32, String> {
    let bytes = memory.get(address..address + 4).ok_or_else(|| format!("read outside memory at 0x{address:X}"))?;
    Ok(u32::from_le_bytes(bytes.try_into().unwrap()))
}

fn put_u32(memory: &mut Vec<u8>, address: usize, value: u32) -> Result<(), String> {
    let end = address.checked_add(4).ok_or("memory address overflow")?;
    if memory.len() < end {
        return Err(format!("global memory does not cover 0x{end:X}"));
    }
    memory[address..end].copy_from_slice(&value.to_le_bytes());
    Ok(())
}

fn program_name(vm: &Vm) -> &str {
    vm.programs
        .get(vm.current_program)
        .and_then(|program| program.script_name.as_deref())
        .unwrap_or("<unknown>")
}

fn current_offset(vm: &Vm) -> Option<u32> {
    vm.programs
        .get(vm.current_program)
        .and_then(|program| program.instructions.get(vm.pc))
        .map(|instruction| instruction.offset as u32)
}

fn registration_snapshot(vm: &Vm, address: usize) -> Result<String, String> {
    let raw = u32_at(&vm.memory, address)?;
    let shadow = vm
        .mem_values
        .get(&(address as u32))
        .map(value_summary)
        .unwrap_or_else(|| "<no-rust-shadow>".into());
    Ok(format!("address=0x{address:08X} raw=0x{raw:08X} shadow={shadow}"))
}

fn main_result() -> Result<(), String> {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    let input_pin = PathBuf::from(arg_value(&args, "--input-pin")?);
    let expected_pin_sha = arg_value(&args, "--input-pin-sha256")?;
    if sha256_file(&input_pin)? != expected_pin_sha {
        return Err("input pin SHA-256 mismatch".into());
    }

    let archive_path = PathBuf::from(ARCHIVE_PATH);
    let archive_bytes = fs::read(&archive_path).map_err(|e| format!("read read-only sysprg.arc: {e}"))?;
    if archive_bytes.len() != ARCHIVE_BYTES || sha256(&archive_bytes) != ARCHIVE_SHA256 {
        return Err("read-only sysprg.arc archive pin mismatch".into());
    }
    let archive_file = File::open(&archive_path).map_err(|e| format!("open read-only sysprg.arc: {e}"))?;
    let manager = ResourceManager::from_authorized_files(
        PathBuf::from(GAME_ROOT),
        vec![(archive_path.clone(), archive_file)],
    )
    .map_err(|e| format!("index explicit read-only sysprg.arc: {e}"))?;

    let driver = load_member(&manager, "scrdrv._bp", DRIVER_BYTES, DRIVER_SHA256)?;
    let scrctrl = load_member(&manager, "scrctrl._bp", SCRCTRL_BYTES, SCRCTRL_SHA256)?;
    let scrmsg = load_member(&manager, "scrmsg._bp", SCRMSG_BYTES, SCRMSG_SHA256)?;
    let scrgrp1 = load_member(&manager, "scrgrp1._bp", SCRGRP1_BYTES, SCRGRP1_SHA256)?;
    let event_bytes = fs::read(EVENT_PATH).map_err(|e| format!("read pinned event source: {e}"))?;
    if event_bytes.len() != EVENT_BYTES || sha256(&event_bytes) != EVENT_SHA256 {
        return Err("read-only event source file pin mismatch".into());
    }
    let event_span = event_bytes
        .get(EVENT_SPAN_START..EVENT_SPAN_END)
        .ok_or("event span not present")?;
    if sha256(event_span) != EVENT_SPAN_SHA256 {
        return Err("DrawFilm source span SHA mismatch".into());
    }

    let mut vm = Vm::new();
    let root = host_trampoline();
    vm.start(&root);
    let options = VmRunOptions {
        max_steps: 1,
        trace: false,
        fail_on_stub: true,
        collect_diagnostics: true,
    };
    let mut api = CandidateApi::default();
    let mut steps = 0usize;
    let mut terminal = "step_limit".to_string();
    let mut report_line = String::new();
    let mut trace = Vec::<String>::new();
    let mut bootstrap_return: Option<i32> = None;
    let mut driver_init_started = false;
    let mut driver_init_returned = false;
    let mut scrctrl_init_entered = false;
    let mut scrctrl_init_returned = false;
    let mut scrmsg_init_entered = false;
    let mut scrmsg_init_returned = false;
    let mut scrgrp1_init_entered = false;
    let mut scrgrp1_init_returned = false;
    let mut ring_seeded = false;
    let mut helper_entry_seen = false;
    let mut helper_returned_to_root = false;
    let mut helper_return_stack: Option<String> = None;
    let mut sub903_entry = false;
    let mut sub903_return = false;
    let mut sub903_return_value: Option<String> = None;
    let mut callback151_entry = false;
    let mut callback151_return = false;
    let mut callback151_return_value: Option<String> = None;
    let mut validations: Vec<String> = Vec::new();
    let mut action44_check_entry = false;
    let mut action44_check_return: Option<String> = None;
    let mut action44_record = 0x1B44 + 0x44 * 0x1B8;
    let mut source_helper_exit_offset: Option<u32> = None;
    let mut source_helper_callback_14e84_result: Option<String> = None;
    let mut ring_before: Option<Vec<u32>> = None;
    let mut root_program_ids = HashMap::<String, usize>::new();

    while steps < MAX_VM_STEPS {
        let before_name = program_name(&vm).to_string();
        let before_offset = current_offset(&vm);
        let before_pc = vm.pc;
        let before_call_depth = vm.call_stack.len();

        if before_name == DRIVER_NAME && before_pc == 2 && bootstrap_return.is_none() {
            // The host consumes the native Sys80:70 success value at this explicit boundary.
            let result = vm.stack.pop().ok_or("Sys80:70 result missing at host bootstrap boundary")?;
            let Value::Int(ok) = result else {
                return Err(format!("Sys80:70 returned non-integer {}", value_summary(&result)));
            };
            if ok != 1 || vm.memory.len() < GLOBAL_REQUIRED_END {
                return Err(format!(
                    "Sys80:70 exp6 setup failed/undersized: status={ok} memlen=0x{:X} required_end=0x{:X}",
                    vm.memory.len(), GLOBAL_REQUIRED_END
                ));
            }
            bootstrap_return = Some(ok);
            trace.push(format!(
                "host Sys80:70 exp6 success: allocation=0x{:X} required_source_init_end=0x{:X}",
                GLOBAL_SIZE, GLOBAL_REQUIRED_END
            ));
        }

        if before_name == DRIVER_NAME && before_pc == 2 && bootstrap_return == Some(1) {
            vm.stack.push(Value::Program(Arc::new(driver.clone())));
        } else if before_name == DRIVER_NAME && before_pc == 3 && driver_init_returned {
            vm.stack.push(Value::Program(Arc::new(scrctrl.clone())));
        } else if before_name == DRIVER_NAME && before_pc == 4 && scrctrl_init_returned {
            vm.stack.push(Value::Program(Arc::new(scrmsg.clone())));
        } else if before_name == DRIVER_NAME && before_pc == 5 && scrmsg_init_returned {
            vm.stack.push(Value::Program(Arc::new(scrgrp1.clone())));
        }

        if before_name == DRIVER_NAME && before_pc == 8 && scrgrp1_init_returned && !ring_seeded {
            trace.push(format!(
                "registration_snapshot_14E84={}",
                registration_snapshot(&vm, CALLBACK_14E84)?
            ));
            trace.push(format!(
                "registration_snapshot_14F04={}",
                registration_snapshot(&vm, SCRCTRL_14F04)?
            ));
            trace.push(format!(
                "registration_snapshot_slot151={}",
                registration_snapshot(&vm, SLOT_151)?
            ));
            trace.push(format!(
                "registration_snapshot_slot380={}",
                registration_snapshot(&vm, SLOT_380)?
            ));

            let event_args = [0i32, 0, 256, 0, 0, 0];
            let wrapper_cells = [0u32, 0, 0, 256, 0, 0, 0, 0];
            put_u32(&mut vm.memory, RING_DEPTH, wrapper_cells.len() as u32)?;
            for (index, value) in wrapper_cells.iter().enumerate() {
                put_u32(&mut vm.memory, RING_CELL0 + index * 4, *value)?;
            }
            ring_before = Some(wrapper_cells.to_vec());
            ring_seeded = true;
            trace.push(format!(
                "event={} source_args={event_args:?} wrapper_cells_bottom_to_top={wrapper_cells:?} depth={}",
                EVENT_SOURCE_ID,
                wrapper_cells.len()
            ));
            trace.push(format!(
                "source_model_ring_seeded_after_scrdrv_sub527_scrctrl_scrmsg_scrgrp1_init=true action44_slot_addr=0x{action44_record:08X} initial_action44_status={}",
                u32_at(&vm.memory, action44_record)?
            ));
        }

        let before_stack = values_summary(&vm.stack);
        let report = vm.run_loaded(&mut api, &options);
        steps += report.steps;
        let after_name = program_name(&vm).to_string();
        let after_offset = current_offset(&vm);
        let after_stack = values_summary(&vm.stack);
        let after_depth = vm.call_stack.len();

        if before_name == DRIVER_NAME && before_offset == Some(0x17) && after_name == DRIVER {
            if !driver_init_started {
                let init_pc = vm.programs[vm.current_program]
                    .labels
                    .get(&0x527)
                    .copied()
                    .ok_or("scrdrv sub_00000527 label not parsed")?;
                vm.pc = init_pc;
                driver_init_started = true;
                root_program_ids.insert(DRIVER.to_string(), vm.current_program);
                trace.push(format!(
                    "host_init_entry=scrdrv._bp+0x527 selected_from_exact_pinned_source_function program_index={}",
                    vm.current_program
                ));
            }
        } else if before_name == DRIVER_NAME && before_offset == Some(0x18) && after_name == SCRCTRL {
            scrctrl_init_entered = true;
            root_program_ids.insert(SCRCTRL.to_string(), vm.current_program);
            trace.push(format!("program_init_entered={SCRCTRL} source_entry=0x10 same_vm=true"));
        } else if before_name == DRIVER_NAME && before_offset == Some(0x19) && after_name == SCRMSG {
            scrmsg_init_entered = true;
            root_program_ids.insert(SCRMSG.to_string(), vm.current_program);
            trace.push(format!("program_init_entered={SCRMSG} source_entry=0x10 same_vm=true"));
        } else if before_name == DRIVER_NAME && before_offset == Some(0x1A) && after_name == SCRGRP1 {
            scrgrp1_init_entered = true;
            root_program_ids.insert(SCRGRP1.to_string(), vm.current_program);
            trace.push(format!("program_init_entered={SCRGRP1} source_entry=0x10 same_vm=true"));
        }

        if before_name == DRIVER && before_offset == Some(0x7AB) {
            trace.push(format!(
                "scrdrv_sub527_14E84_registration_source_pc=0x7AB stack_before={before_stack}"
            ));
        }
        if before_name == DRIVER && before_offset == Some(0x7B3) {
            trace.push(format!("scrdrv_sub527_14E84_store_complete stack_after={after_stack}"));
        }
        if before_name == DRIVER && before_offset == Some(0x903) {
            sub903_entry = true;
            trace.push(format!(
                "real_registered_callback14E84_sub903_entry stack={before_stack} call_depth={before_call_depth}"
            ));
        }
        if before_name == DRIVER && before_offset == Some(0x95B) {
            source_helper_exit_offset = Some(0x95B);
        }
        if before_name == DRIVER && after_name == SCRGRP1 && after_depth < before_call_depth {
            if sub903_entry && !sub903_return {
                sub903_return = true;
                sub903_return_value = vm.stack.last().map(value_summary);
                source_helper_callback_14e84_result = sub903_return_value.clone();
                trace.push(format!(
                    "real_registered_callback14E84_sub903_return_from=0x95B to={after_offset:?} result={:?} stack={after_stack}",
                    sub903_return_value
                ));
            }
        }
        if before_name == SCRMSG && before_offset == Some(0x2367) {
            callback151_entry = true;
            trace.push(format!(
                "real_registered_slot151_sub2367_entry stack={before_stack} call_depth={before_call_depth}"
            ));
        }
        if before_name == SCRMSG && before_offset == Some(0x237A) {
            trace.push(format!("real_registered_slot151_sub2367_ret_pc=0x237A"));
        }
        if before_name == SCRMSG && after_name == SCRGRP1 && after_depth < before_call_depth {
            if callback151_entry && !callback151_return {
                callback151_return = true;
                callback151_return_value = vm.stack.last().map(value_summary);
                trace.push(format!(
                    "real_registered_slot151_sub2367_return_to_scrgrp1 result={:?} stack={after_stack}",
                    callback151_return_value
                ));
            }
        }
        if before_name == DRIVER && after_name == DRIVER_NAME && before_offset == Some(0x85D) {
            driver_init_returned = true;
            trace.push(format!("scrdrv_sub527_return_to_host_driver stack={after_stack}"));
        }
        if before_name == SCRCTRL && after_name == DRIVER_NAME && after_offset == Some(0x19) {
            scrctrl_init_returned = true;
            trace.push(format!("program_init_returned={SCRCTRL} same_vm=true"));
        }
        if before_name == SCRMSG && after_name == DRIVER_NAME && after_offset == Some(0x1A) {
            scrmsg_init_returned = true;
            trace.push(format!("program_init_returned={SCRMSG} same_vm=true"));
        }
        if before_name == SCRGRP1 && after_name == DRIVER_NAME && after_offset == Some(0x1B) {
            scrgrp1_init_returned = true;
            trace.push(format!("program_init_returned={SCRGRP1} same_vm=true"));
        }

        if before_name == SCRCTRL && before_offset == Some(0x744) {
            trace.push(format!("scrctrl_14F04_handler_entry stack={before_stack}"));
        }
        if before_name == SCRCTRL && after_name == SCRGRP1 && after_depth < before_call_depth {
            validations.push(format!("ret_to=0x{:04X} result={}", after_offset.unwrap_or_default(), vm.stack.last().map(value_summary).unwrap_or_else(|| "<empty>".into())));
        }
        if before_name == SCRGRP1 && before_offset == Some(0x20B4) {
            trace.push(format!("drawfilm_sub204B_entry stack={before_stack}"));
        }
        if before_name == SCRGRP1 && before_offset == Some(0x2075) {
            trace.push("drawfilm_sub204B_calls_registered_callback_slot151".into());
        }
        if before_name == SCRGRP1 && before_offset == Some(0x2086) {
            action44_check_entry = true;
            trace.push(format!(
                "drawfilm_slot44_action_check_sub4F86_entry slot_address=0x{action44_record:08X} status={}",
                u32_at(&vm.memory, action44_record)?
            ));
        }
        if before_name == SCRGRP1 && before_offset == Some(0x4F1A) {
            action44_check_return = vm.stack.last().map(value_summary);
            trace.push(format!("drawfilm_slot44_action_check_sub4F86_return result={action44_check_return:?}"));
        }
        if before_name == SCRGRP1 && before_offset == Some(0x4A2E) {
            trace.push(format!("drawfilm_local_sub4A2E_entry stack={before_stack}"));
        }
        if before_name == SCRGRP1 && before_offset == Some(0x4EC2) {
            trace.push(format!("drawfilm_action_record_sub4EC2_entry stack={before_stack}"));
        }
        if before_name == SCRGRP1 && before_offset == Some(0x21D4) {
            helper_entry_seen = true;
            trace.push(format!(
                "drawfilm_slot380_sub21D4_entry event={} source_args=[0,0,256,0,0,0] ring_cells={:?} stack={before_stack}",
                EVENT_SOURCE_ID,
                ring_before
            ));
        }
        if before_name == SCRGRP1 && after_name == DRIVER_NAME && after_offset == Some(0x23) && helper_entry_seen {
            helper_returned_to_root = true;
            helper_return_stack = Some(after_stack.clone());
            trace.push(format!(
                "drawfilm_slot380_helper_returned_to_root after_call_pc=0x22 stack={after_stack} nested_depth={before_call_depth}->{after_depth}"
            ));
        }

        if report.stop_reason.is_fatal() {
            terminal = format!("fatal_{:?}", report.stop_reason);
            report_line = format!(
                "stop={:?} program={} pc={} offset={:?} calls={:?} stubs={:?}",
                report.stop_reason, report.program, report.pc, report.offset, report.calls, report.stubs
            );
            break;
        }
        if report.stop_reason != VmStopReason::WatchdogExceeded
            && report.stop_reason != VmStopReason::QuantumExhausted
        {
            terminal = format!("{:?}", report.stop_reason);
            report_line = format!(
                "stop={:?} program={} pc={} offset={:?} calls={:?} stubs={:?}",
                report.stop_reason, report.program, report.pc, report.offset, report.calls, report.stubs
            );
            break;
        }
        report_line = format!(
            "stop={:?} program={} pc={} offset={:?} calls={:?} stubs={:?}",
            report.stop_reason, report.program, report.pc, report.offset, report.calls, report.stubs
        );
    }

    let current_filter_handle = u32_at(&vm.memory, 0x13E3C)?;
    let cached_color_or_value = u32_at(&vm.memory, 0x169D0 + 0xB0E0)?;
    let cached_second_value = u32_at(&vm.memory, 0x169D0 + 0xB0E4)?;
    let cached_filter_value = u32_at(&vm.memory, 0x169D0 + 0xB0E8)?;
    let cached_source_arg3 = u32_at(&vm.memory, 0x169D0 + 0xB0EC)?;
    let final_action44_status = u32_at(&vm.memory, action44_record)?;

    println!("fixture_kind=official_ethornell_vm_same_vm_drawfilm_helper_candidate");
    println!("claim_class=explicit_host_bootstrap_candidate_and_source_model_helper_execution");
    println!("official_core_commit={CORE_COMMIT}");
    println!("input_pin={}", input_pin.display());
    println!("input_pin_sha256={expected_pin_sha}");
    println!("event_source_id={EVENT_SOURCE_ID}");
    println!("event_source_sha256={EVENT_SHA256}");
    println!("event_span=0x{EVENT_SPAN_START:X}..0x{EVENT_SPAN_END:X}");
    println!("event_span_sha256={EVENT_SPAN_SHA256}");
    println!("event_dispatch_pc=0x0104");
    println!("event_args=[0,0,256,0,0,0]");
    println!("wrapper_cells_bottom_to_top=[0,0,0,256,0,0,0,0]");
    println!("host_bootstrap_syscall=80:70");
    println!("host_bootstrap_exp={GLOBAL_EXPONENT}");
    println!("host_bootstrap_global_bytes=0x{GLOBAL_SIZE:X}");
    println!("host_bootstrap_source_required_end=0x{GLOBAL_REQUIRED_END:X}");
    println!("host_bootstrap_return={bootstrap_return:?}");
    println!("host_bootstrap_is_explicit=true");
    println!("original_sys80_70_caller_and_exp_observed=false");
    println!("scrdrv_sub527_executed_same_vm={driver_init_started}");
    println!("scrdrv_sub527_returned={driver_init_returned}");
    let scrctrl_initialized = scrctrl_init_entered && scrctrl_init_returned;
    let scrmsg_initialized = scrmsg_init_entered && scrmsg_init_returned;
    let scrgrp1_initialized = scrgrp1_init_entered && scrgrp1_init_returned;
    println!("scrctrl_program_initialized_same_vm={scrctrl_initialized}");
    println!("scrmsg_program_initialized_same_vm={scrmsg_initialized}");
    println!("scrgrp1_program_initialized_same_vm={scrgrp1_initialized}");
    println!("callback14e84_sub903_entry_observed={sub903_entry}");
    println!("callback14e84_sub903_return_observed={sub903_return}");
    println!("callback14e84_sub903_return_value={source_helper_callback_14e84_result:?}");
    println!("slot151_sub2367_entry_observed={callback151_entry}");
    println!("slot151_sub2367_return_observed={callback151_return}");
    println!("slot151_sub2367_return_value={callback151_return_value:?}");
    println!("action44_sub4f86_entry_observed={action44_check_entry}");
    println!("action44_sub4f86_return_value={action44_check_return:?}");
    println!("action44_slot_status_final={final_action44_status}");
    println!("scrctrl_validation_returns={validations:?}");
    println!("drawfilm_slot380_helper_entry_observed={helper_entry_seen}");
    println!("drawfilm_source_model_helper_returned_to_root={helper_returned_to_root}");
    println!("drawfilm_source_model_helper_return_stack={helper_return_stack:?}");
    println!("source_bcs_wrapper_body_executed=false");
    println!("source_bcs_wrapper_return_observed=false");
    println!("np_fadess_source_call_returned=false");
    println!("original_bgi_runtime_observed=false");
    println!("original_bgi_source_call_returned=false");
    println!("actual_rendered_pixels_observed=false");
    println!("visual_complete=false");
    println!("sink_accepted=false");
    println!("graph_call_count={}", api.graph_trace.len());
    println!("candidate_filter_object_count={}", api.filters.len());
    println!("candidate_filter_global_13e3c=0x{current_filter_handle:08X}");
    println!("candidate_cached_color_or_value=0x{cached_color_or_value:08X}");
    println!("candidate_cached_second_value=0x{cached_second_value:08X}");
    println!("candidate_cached_filter_value=0x{cached_filter_value:08X}");
    println!("candidate_cached_source_arg3=0x{cached_source_arg3:08X}");
    for line in &api.graph_trace {
        println!("graph_trace={line}");
    }
    for (handle, object) in &api.filters {
        println!(
            "filter_object handle=0x{:08X} class={} target_size=0x{:X} registered={} config={:?} display_state_value={:?}",
            *handle as u32, object.target_class, object.target_native_size,
            object.allocated_and_registered, object.raw_config, object.display_state_value
        );
    }
    for line in &trace {
        println!("trace={line}");
    }
    println!("steps={steps}");
    println!("terminal_reason={terminal}");
    println!("last_vm_report={report_line}");

    if bootstrap_return != Some(1)
        || !driver_init_started
        || !driver_init_returned
        || !scrctrl_init_entered
        || !scrctrl_init_returned
        || !scrmsg_init_entered
        || !scrmsg_init_returned
        || !scrgrp1_init_entered
        || !scrgrp1_init_returned
        || !sub903_entry
        || !sub903_return
        || !helper_entry_seen
        || !helper_returned_to_root
        || !callback151_entry
        || !callback151_return
        || !action44_check_entry
        || action44_check_return.as_deref() != Some("Int(1)")
    {
        return Err(format!(
            "required init/helper closure incomplete: boot={bootstrap_return:?} driver={driver_init_started}/{driver_init_returned} ctrl={scrctrl_init_entered}/{scrctrl_init_returned} msg={scrmsg_init_entered}/{scrmsg_init_returned} grp={scrgrp1_init_entered}/{scrgrp1_init_returned} sub903={sub903_entry}/{sub903_return} slot151={callback151_entry}/{callback151_return} action44={action44_check_entry}/{action44_check_return:?} helper={helper_entry_seen}/{helper_returned_to_root} terminal={terminal}"
        ));
    }
    if terminal != "Completed" {
        return Err(format!("official VM candidate did not complete root trampoline: {terminal}"));
    }
    Ok(())
}

fn main() {
    let args = std::env::args().skip(1).collect::<Vec<_>>();
    let result = match args.first().map(String::as_str) {
        Some("wave-probe") => retained_session::wave_probe(&args[1..]),
        Some("wave-raster-vectors") => wave_raster::probe(&args[1..]),
        Some("semantics-probe") => retained_session::semantics_probe(&args[1..]),
        Some("filter-vectors") => filter_motion::probe(&args[1..]),
        Some("serve" | "serve-stdio" | "submit" | "close") => retained_session::run(&args[0], &args[1..]),
        _ => main_result(),
    };
    if let Err(error) = result {
        eprintln!("FIXTURE_NOT_PASSED: {error}");
        std::process::exit(20);
    }
}
