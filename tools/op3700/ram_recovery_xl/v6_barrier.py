"""Private subprocess gate: before exact parent grant, never executes worker."""
import os,sys
def main():
    fd=int(sys.argv[1]);args=sys.argv[2:]
    try:
        g=os.read(fd,1)
    finally:
        os.close(fd)
    if g!=b'G' or not args:return 125
    os.execv(args[0],args)
if __name__=='__main__':raise SystemExit(main())
