"""Fetch a bounded public byte prefix, not a representative clinical dataset."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tempfile

URL='https://dataverse.harvard.edu/api/access/datafile/6180620'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--bytes',type=int,default=2097152)
    args=ap.parse_args()
    if args.bytes<1024:raise ValueError('Minimum range is 1024 bytes')
    if args.output.exists():raise FileExistsError(args.output)
    # curl follows Dataverse's signed redirect; never log that temporary URL.
    with tempfile.TemporaryDirectory() as temporary:
        raw=Path(temporary)/'range.part'
        result=subprocess.run(['curl','--silent','--show-error','--fail','--location',
            '--max-time','45','--max-filesize',str(args.bytes),'--range',f'0-{args.bytes-1}',
            '--output',str(raw),'--write-out','%{http_code}',URL],
            check=True,capture_output=True,text=True)
        if result.stdout.strip()!='206':raise ValueError('Expected HTTP 206 range response')
        data=raw.read_bytes()
        if len(data)>args.bytes:raise ValueError('Server ignored byte limit')
        content_range=f'bytes=0-{args.bytes-1} (requested; final HTTP 206)'
    data=data[:data.rfind(b'\n')+1]
    reader=csv.reader(io.StringIO(data.decode('utf-8')),strict=True)
    header=next(reader);count=0
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8',newline='') as handle:
        writer=csv.writer(handle);writer.writerow(header)
        for row in reader:
            if len(row)!=len(header):raise ValueError('Incomplete CSV record')
            writer.writerow(row);count+=1
    metadata=dict(source=URL,content_range=content_range,rows=count,
                  scope='public_file_byte_prefix_not_representative_not_user_local_file',
                  sha256=hashlib.sha256(args.output.read_bytes()).hexdigest())
    args.output.with_suffix('.source.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    print(json.dumps(metadata))

if __name__=='__main__':main()
