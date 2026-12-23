// Evaluate this local file as an async function in functions.exec.
// args may only be numeric selection and letter codes from the signed guide.
async (args) => {
  if (!/^[-\w ,]+$/.test(args)) throw Error("Use only documented viewer options");
  let b = "", parts = 1;
  for (let i = 0; i < parts; ++i) {
    const cmd = "& '工程/我们没有翅膀——格雷塔迦露德与柳木原/UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作/speech/inspection/eventcritical/view.ps1' "+args+" -Part "+i;
    const r=await tools.exec_command({cmd,max_output_tokens:1500000});
    if (r.exit_code!==0) {text(r.output.slice(0,650));return}
    const [m,s]=r.output.trim().split("|");
    parts=Number(m);
    if(!(parts>=1&&parts<81&&s))throw Error("Viewer did not return a complete image");
    b+=s;
  }
  image("data:image/png;base64,"+b)
}
