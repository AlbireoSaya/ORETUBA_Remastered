"""Read-only audits and index filtering, including all three 224 branches."""
import importlib.util
import eligible
eligible.install()
spec=importlib.util.spec_from_file_location("recheck_r04",eligible.HERE.parent/"r04/recheck.py")
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
if __name__=="__main__":
    prior.audit.main()

