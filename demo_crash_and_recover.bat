@echo off
REM demo_crash_and_recover.bat (final Windows-safe)
set PY=python

echo ===== SimpleFS Demo: init disk =====
%PY% -c "from simplefs import Disk, SimpleFS; d=Disk('demo_disk.img', create_if_missing=True); fs=SimpleFS(d); print('Initialized demo_disk.img'); d.close()"

echo ===== Create and write /hello.txt =====
REM create helper script
> create_and_write.py echo from simplefs import Disk, SimpleFS
>> create_and_write.py echo d=Disk('demo_disk.img')
>> create_and_write.py echo fs=SimpleFS(d)
>> create_and_write.py echo try:
>> create_and_write.py echo     fs.create_file('/hello.txt')
>> create_and_write.py echo except Exception as e:
>> create_and_write.py echo     print('create_file:', e)
>> create_and_write.py echo try:
>> create_and_write.py echo     fs.write_file('/hello.txt',0,b'Hello from Demo GUI')
>> create_and_write.py echo     print('Wrote /hello.txt')
>> create_and_write.py echo except Exception as e:
>> create_and_write.py echo     print('write_file:', e)
>> create_and_write.py echo d.close()

%PY% create_and_write.py
del create_and_write.py

echo ===== Show files before crash =====
%PY% -c "from simplefs import Disk, SimpleFS; d=Disk('demo_disk.img'); fs=SimpleFS(d); fs.list_files(); d.close()"

echo ===== Simulate raw crash: write raw bytes into block 10 =====
%PY% -c "from simplefs import Disk; d=Disk('demo_disk.img'); d.write_block(10,b'CRASH_ORPHAN_DATA'); d.close(); print('Raw wrote to block 10 (orphan)')"

echo ===== Run fsck (check) =====
%PY% -c "from simplefs import Disk, SimpleFS; d=Disk('demo_disk.img'); fs=SimpleFS(d); fs.fsck(repair=False); d.close()"

echo ===== Run fsck --repair =====
%PY% -c "from simplefs import Disk, SimpleFS; d=Disk('demo_disk.img'); fs=SimpleFS(d); fs.fsck(repair=True); fs.list_files(); d.close()"

echo ===== Export recovered file from lost+found if exists =====
REM create export helper (escape '>' when printing arrow)
> export_recovered.py echo from simplefs import Disk, SimpleFS
>> export_recovered.py echo d=Disk('demo_disk.img')
>> export_recovered.py echo fs=SimpleFS(d)
>> export_recovered.py echo cnt = 0
>> export_recovered.py echo for p in list(fs.meta.get('inodes',{}).keys()):
>> export_recovered.py echo     if p.startswith('/lost+found/orphan_'):
>> export_recovered.py echo         data = fs.read_file(p,0,fs.meta['inodes'][p]['size'])
>> export_recovered.py echo         out = p.replace('/','_').strip('_') + '.bin'
>> export_recovered.py echo         open(out,'wb').write(data)
>> export_recovered.py echo         line = f"Exported {p} -^> {out}"
>> export_recovered.py echo         print(line)
>> export_recovered.py echo         cnt += 1
>> export_recovered.py echo print('Exported', cnt, 'files')
>> export_recovered.py echo d.close()

%PY% export_recovered.py
del export_recovered.py

echo ===== Launch GUI (Beautiful Animated) =====
start "" %PY% pyqt_gui_beautiful_animated.py

echo Demo script finished.
pause
