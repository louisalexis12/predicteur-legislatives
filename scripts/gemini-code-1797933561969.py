import os, glob
print("cwd:", os.getcwd())
print("files:", sorted(glob.glob("**/*", recursive=True))[:100])