"""Corrected chapters only, unless --continue-main is explicit."""
if __name__=="__main__":
    from repairs import main
    raise SystemExit(main())
