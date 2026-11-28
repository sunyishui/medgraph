"""Start only this project's local services. No system service or global environment change."""
import json,os,pathlib,socket,subprocess,time
P=pathlib.Path(__file__).resolve().parents[1]
N=P/"runtime/neo4j/neo4j-community-5.26.0";J=P/"runtime/java21/jdk-21.0.13.1+2-jre"
def listening(port):
    with socket.socket() as s:s.settimeout(.5);return s.connect_ex(("127.0.0.1",port))==0
def start_db():
    if listening(7689):print("Neo4j port already listening",flush=True);return
    cp=os.pathsep.join([str(N/"lib/*"),str(N/"plugins/*"),str(N/"conf")])
    args=[str(J/"bin/java.exe"),"-Xms256m","-Xmx512m","-Dfile.encoding=UTF-8",
      "--add-opens=java.base/java.nio=ALL-UNNAMED","--add-opens=java.base/java.io=ALL-UNNAMED",
      "--add-opens=java.base/sun.nio.ch=ALL-UNNAMED","--enable-native-access=ALL-UNNAMED",
      "-Dio.netty.tryReflectionSetAccessible=true","-cp",cp,"org.neo4j.server.CommunityEntryPoint",
      "--home-dir",str(N),"--config-dir",str(N/"conf")]
    log=(P/"runs/neo4j-direct.log").open("ab")
    child=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    (P/"runs/neo4j-process.json").write_text(json.dumps({"pid":child.pid,"bind":"127.0.0.1:7689","mode":"official Java entrypoint with lib/plugins/conf classpath"}),encoding="utf-8")
    for _ in range(45):
        if listening(7689):print("Neo4j ready",flush=True);return
        if child.poll() is not None:raise RuntimeError("Neo4j exited; inspect runs/neo4j-direct.log and runtime logs")
        time.sleep(1)
    raise RuntimeError("Neo4j readiness timeout; inspect logs")
if __name__=="__main__":start_db()

