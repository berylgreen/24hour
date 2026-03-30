import subprocess

process = subprocess.Popen(
    "IS_SANDBOX=1 claude -p 'run ls -la'", 
    shell=True,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    stdin=subprocess.PIPE,
    text=True
)

for line in process.stdout:
    print("GOT REDIRECTED: " + repr(line))
