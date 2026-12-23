"""r11 primary. Use -B -X utf8; never run alongside an existing controller."""
if __name__=="__main__":
    from controller import main
    raise SystemExit(main())

