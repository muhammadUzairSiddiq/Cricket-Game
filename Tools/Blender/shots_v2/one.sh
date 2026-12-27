B=/d/Tools/Blender/blender-5.3.1-windows-x64/blender.exe; timeout 200 $B -b --python-exit-code 3 --python shotseq.py -- $1 2>&1 | grep -E "^SHOT|Error|line " > shots/$1.txt
