"""Download only project-local runtime files; incomplete files remain .part."""
import pathlib,urllib.request,zipfile,hashlib,time
P=pathlib.Path(__file__).resolve().parents[1]
R=P/"runtime"
FILES=[
("https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jre_x64_windows_hotspot_21.0.13.1_2.zip","java21.zip","java21"),
("https://dist.neo4j.org/neo4j-community-5.26.0-windows.zip","neo4j5.26.zip","neo4j"),
("https://github.com/neo4j/apoc/releases/download/5.26.0/apoc-5.26.0-core.jar","apoc-5.26.0-core.jar",None),
("https://github.com/neo4j/graph-data-science/releases/download/2.13.2/neo4j-graph-data-science-2.13.2.jar","neo4j-graph-data-science-2.13.2.jar",None)]
def archive_ok(path):
    try:
        with zipfile.ZipFile(path) as z: return z.testzip() is None
    except (OSError,zipfile.BadZipFile):return False
for url,name,folder in FILES:
    target=R/name
    if not archive_ok(target):
        partial=target.with_name(name+".part")
        print("Downloading",name,flush=True)
        with urllib.request.urlopen(url,timeout=45) as response,partial.open("wb") as f:
            expected=response.headers.get("Content-Length")
            total=0
            while chunk:=response.read(65536):
                f.write(chunk);total+=len(chunk)
        if expected and total!=int(expected): raise ValueError("Incomplete download: "+name)
        if not archive_ok(partial):raise ValueError("Invalid archive: "+name)
        partial.replace(target)
    if name=="java21.zip":
        digest=hashlib.sha256(target.read_bytes()).hexdigest()
        if digest!="e15ee1e54a5a3b38027a09cedfa87bc3348d7dd3ce50866dd3d9671d7fffc6c1":raise ValueError("Java checksum mismatch")
    if folder and not (R/folder).exists():
        with zipfile.ZipFile(target) as z:z.extractall(R/folder)
    print(name,"verified",target.stat().st_size,flush=True)

