use std::collections::HashMap;
use std::fs::File;
use std::path::{Path, PathBuf};
use std::sync::Arc;

use sha2::{Digest, Sha256};

use ethornell_archive::ResourceManager;
use ethornell_script::{
    BpInstruction, BpInstructionBytes, BpOpcode, BpOperand, BpProgram, parse_bp_program,
};
use ethornell_vm::{
    GraphApi, NativeCallFrame, SoundApi, SysApi, Value, Vm, VmError, VmResult,
    VmRunOptions,
};

const ROOT: &str = r"E:\ZCode Workspace\Galgame\工程\涅布＊普拉斯\游戏本体";
const ARCHIVE: &str = r"E:\ZCode Workspace\Galgame\工程\涅布＊普拉斯\游戏本体\sysprg.arc";
const TARGET_NAME: &str = "sysprg.arc:scrslct2._bp";
const TARGET_BYTES: usize = 26_528;
const TARGET_SHA256: &str = "41b9f1600874ddc77f6eae845339857e6f207d1beab82bbf703327fe2c1f3a4f";
const SLOT16E_ADDRESS: u32 = 0x0001_4438; // 0x13E80 + (0x16E * 4)
const TARGET_HANDLER_OFFSET: u32 = 0x0000_3BE1;
const FIRST_UNKNOWN_CALLBACK_OFFSET: u32 = 0x0000_3BED;

#[derive(Default)]
struct RejectExternal;

impl SysApi for RejectExternal {
    fn call_sys(&mut self, _call: &mut NativeCallFrame) -> VmResult<Value> {
        Err(VmError::Runtime(
            "FIXTURE_TYPED_STOP: unsupported external SysApi reached".into(),
        ))
    }
}

impl GraphApi for RejectExternal {
    fn call_graph(&mut self, _call: &mut NativeCallFrame) -> VmResult<Value> {
        Err(VmError::Runtime(
            "FIXTURE_TYPED_STOP: unsupported external GraphApi reached".into(),
        ))
    }
}

impl SoundApi for RejectExternal {
    fn call_sound(&mut self, _call: &mut NativeCallFrame) -> VmResult<Value> {
        Err(VmError::Runtime(
            "FIXTURE_TYPED_STOP: unsupported external SoundApi reached".into(),
        ))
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

fn host_fixture_trampoline() -> BpProgram {
    // The official VM runs these existing BP opcodes in order:
    //   CALL the supplied parsed scrslct2 Program (real module init/return),
    //   push a host-fixture 300 operand, load the live slot16E target, CALL it,
    //   then return. This is not a BCS caller and does not seed the BCS context.
    let code = vec![
        instruction(0x10, 0x16, "call", vec![0x16], vec![]),
        instruction(0x11, 0x02, "push_dword", vec![0x02, 0x2c, 0x01, 0x00, 0x00], vec![BpOperand::U32(300)]),
        instruction(0x16, 0x02, "push_dword", vec![0x02, 0x38, 0x44, 0x01, 0x00], vec![BpOperand::U32(SLOT16E_ADDRESS)]),
        instruction(0x1b, 0x08, "load", vec![0x08, 0x02], vec![BpOperand::U8(2)]),
        instruction(0x1d, 0x16, "call", vec![0x16], vec![]),
        instruction(0x1e, 0x17, "ret", vec![0x17], vec![]),
    ];
    let labels = HashMap::from([
        (0x10, 0),
        (0x11, 1),
        (0x16, 2),
        (0x1b, 3),
        (0x1d, 4),
        (0x1e, 5),
    ]);
    BpProgram {
        script_name: Some("thread1148-explicit-host-fixture".into()),
        functions: Arc::new(Vec::new()),
        strings: Arc::new(Vec::new()),
        instructions: Arc::new(code),
        labels: Arc::new(labels),
        warnings: Vec::new(),
        module_size: 0x0f,
        code: Arc::new(Vec::new()),
    }
}

fn load_target_from_single_archive(root: &Path, archive_path: &Path) -> Result<BpProgram, String> {
    let file = File::open(archive_path).map_err(|e| format!("open read-only archive: {e}"))?;
    let manager = ResourceManager::from_authorized_files(
        root.to_path_buf(),
        vec![(archive_path.to_path_buf(), file)],
    )
    .map_err(|e| format!("index explicit read-only archive: {e}"))?;
    let bytes = manager
        .read_decoded_from_archive("sysprg.arc", "scrslct2._bp")
        .map_err(|e| format!("read target member: {e}"))?;
    if bytes.len() != TARGET_BYTES {
        return Err(format!("target decoded length mismatch: {}", bytes.len()));
    }
    let decoded_sha = Sha256::digest(&bytes)
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect::<String>();
    if decoded_sha != TARGET_SHA256 {
        return Err(format!("target decoded SHA-256 mismatch: {decoded_sha}"));
    }
    Ok(parse_bp_program(Some(TARGET_NAME.to_string()), &bytes))
}

fn main() {
    let root = PathBuf::from(ROOT);
    let archive = PathBuf::from(ARCHIVE);
    let target = match load_target_from_single_archive(&root, &archive) {
        Ok(target) => target,
        Err(error) => {
            eprintln!("INPUT_BLOCKED: {error}");
            std::process::exit(10);
        }
    };

    let mut vm = Vm::new();
    let trampoline = host_fixture_trampoline();
    vm.start(&trampoline);
    // Explicit host fixture supplies only the real parsed BP program handle.
    // The 300 cell is pushed later by the trampoline after real module init.
    vm.stack.push(Value::Program(Arc::new(target)));

    let options = VmRunOptions {
        max_steps: 2_000,
        trace: false,
        fail_on_stub: true,
        collect_diagnostics: true,
    };
    let mut api = RejectExternal;
    let report = vm.run_loaded(&mut api, &options);
    println!("fixture_kind=explicit_host_controller_call");
    println!("module_init=target_BP_default_entry_via_normal_VM_CALL_Program");
    println!("bootstrap_route=scrdrv_and_scrslct_not_executed_by_fixture");
    println!("slot16e_address=0x{SLOT16E_ADDRESS:08X}");
    println!("target_handler_offset=0x{TARGET_HANDLER_OFFSET:08X}");
    println!("fixture_operand=Value::Int(300) on VM operand stack; not BCS global cell");
    println!("steps={}", report.steps);
    println!("pc={}", report.pc);
    println!("offset={:?}", report.offset);
    println!("program={}", report.program);
    println!("stop_reason={:?}", report.stop_reason);
    println!("operand_stack_depth={}", vm.stack.len());
    println!("calls={:?}", report.calls);
    println!("stubs={:?}", report.stubs);
    for line in &report.recent_trace {
        println!("trace={line}");
    }
    let typed_boundary = report.stop_reason == ethornell_vm::VmStopReason::Error
        && report.offset == Some(FIRST_UNKNOWN_CALLBACK_OFFSET)
        && report.program.contains(TARGET_NAME)
        && report.recent_trace.iter().any(|line| {
            line.contains("call to null target") && line.contains("0x00003BED")
        });
    println!("typed_stop_unresolved_14efc={typed_boundary}");
    if !typed_boundary {
        std::process::exit(20);
    }
}



