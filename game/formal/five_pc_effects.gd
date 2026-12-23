extends RefCounted
## An existing validated actor receipt still owns the view and geometry.
## Only these five audited identities may supply CPU samples from the HD view.
const RAW_TO_RECIPE := {
	"5f2e0994dec70c1ace0fb983d6e0241466f048bec93d173b4aff9e95f50cfd12": "asu01a",
	"76259d0038e01d026ee1dfb12454881ee9392464886ae99887acc73b7991fb7d": "asu02g",
	"774ef55844c620364f89d4d61affa47e980242adde3d050edd98691b0a24dd68": "asu02l",
	"94a89809ba232d606b17240b050f48f482e1e4aea307172597e9f960427fd718": "asu01j",
	"dbed9b1229f45736cad2906347668a7d80d05b4a7d2300bc46561c43addf2e0d": "asu01i",
	"f5b3591a49572e0076ab40af9ad83e9f667feb3c7560bb6c83bd6d1fb6279abd": "asu02i",
	"51c0df0625583b6802f0502235226aef6f2c204eb5b57ab53a64cb7b8cc37501": "asu01b",
	"4f79d9f831485303d9aaf8a37c7eed3950ddb39aeab3e6d22bf4e4fb3949135f": "asu02d",
	"d51959c139a796f342a61692f16f61a555b4372e2e296f1c987443fdeb8b3588": "ban01a",
	"ea9e6db6e715e3a889f4bd5a9ef14934bc046f441eaf86e966f9c7e3b111ccc7": "kob02c",
	"c1066947d3380c6785e30de6e2f9b7fe009bbace743b19e09d2e459d2a890681": "kur01d",
}


static func matches(receipt: Dictionary, raw_sha: String) -> bool:
	return RAW_TO_RECIPE.has(raw_sha) and RAW_TO_RECIPE[raw_sha] == receipt.get("recipe") and receipt.get("original_sha256") == raw_sha


static func canvas_word(asset: Dictionary) -> int:
	var word: Variant = asset.get("ot_portrait_effect_word")
	var receipt: Variant = asset.get("scoped_pc_portrait")
	if not receipt is Dictionary or not (word is int or word is float):
		return 0
	if not is_finite(float(word)) or word != floorf(float(word)) or word < 1 or word > 6:
		return 0
	var raw: Variant = receipt.get("original_sha256")
	var uri: Variant = asset.get("files", {}).get("main")
	if not raw is String or not uri is String or uri.get_file().get_basename() != raw:
		return 0
	return int(word) if matches(receipt, raw) else 0
