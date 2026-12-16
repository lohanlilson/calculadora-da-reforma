"""Compila os motores oficiais da Receita Federal e monta a pasta motores/ da Calculadora da Reforma.

  python tools/montar_motores.py                 usa os commits fixados em motores.lock.json
  python tools/montar_motores.py --ultima        usa o último commit de cada repositório (e atualiza o lock)

Requisitos: Git, JDK 25 (JAVA_HOME) e Go 1.27+. Saída em motores/:
  jre/ (Java mínimo via jlink), regime.jar, simples.jar, danfse-lote(.exe),
  calculadora/db/calculadora-pro.db, licencas/, VERSOES.txt
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK = os.path.join(RAIZ, "motores.lock.json")
WIN = os.name == "nt"
REPOS = {
    "regime": "https://github.com/ReceitaFederal/calculadora-rtc-regime-regular.git",
    "simples": "https://github.com/ReceitaFederal/calculadora-rtc-simples-nacional.git",
    "danfse": "https://github.com/ReceitaFederal/calculadora-rtc-gerador-danfse.git",
}
MODULOS_JRE = ("java.base,java.compiler,java.desktop,java.instrument,java.logging,java.management,java.naming,"
               "java.net.http,java.prefs,java.rmi,java.scripting,java.security.jgss,java.security.sasl,java.sql,"
               "java.transaction.xa,java.xml,jdk.crypto.ec,jdk.management,jdk.unsupported,jdk.zipfs,"
               "jdk.httpserver,jdk.naming.dns,jdk.localedata")


def etapa(msg):
    print(f"\n=== {msg} ===", flush=True)


def rodar(cmd, cwd=None, env=None):
    print("$", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, env=env, check=True, shell=WIN and cmd[0].endswith(".cmd"))


def saida(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def mvnw(pasta):
    return os.path.join(pasta, "mvnw.cmd") if WIN else os.path.join(pasta, "mvnw")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ultima", action="store_true", help="usar o último commit de cada repositório")
    ap.add_argument("--trabalho", default=os.path.join(RAIZ, "build", "receita"))
    ap.add_argument("--saida", default=os.path.join(RAIZ, "motores"))
    a = ap.parse_args()

    java_home = os.environ.get("JAVA_HOME")
    if not java_home or not os.path.exists(os.path.join(java_home, "bin", "jlink" + (".exe" if WIN else ""))):
        sys.exit("Defina JAVA_HOME para um JDK 25.")
    lock = json.load(open(LOCK, encoding="utf-8")) if os.path.exists(LOCK) else {}
    os.makedirs(a.trabalho, exist_ok=True)
    env = dict(os.environ)
    env["PATH"] = os.path.join(java_home, "bin") + os.pathsep + env.get("PATH", "")

    # ---- código-fonte
    pastas = {}
    for nome, url in REPOS.items():
        etapa(f"Baixando {nome}")
        p = os.path.join(a.trabalho, os.path.basename(url)[:-4])
        if not os.path.isdir(os.path.join(p, ".git")):
            rodar(["git", "clone", "--quiet", url, p])
        else:
            rodar(["git", "fetch", "--quiet", "origin"], cwd=p)
        alvo = "origin/HEAD" if a.ultima or nome not in lock else lock[nome]
        rodar(["git", "checkout", "--quiet", "--force", alvo], cwd=p)
        lock[nome] = saida(["git", "rev-parse", "HEAD"], cwd=p)
        pastas[nome] = p
    if a.ultima:
        json.dump(lock, open(LOCK, "w", encoding="utf-8"), indent=2)

    # ---- banco de dados (scripts Flyway do regime regular, usado pelas duas calculadoras)
    reg = pastas["regime"]
    etapa("Gerando banco de dados oficial (Flyway)")
    db = os.path.join(reg, "calculadora", "db", "calculadora-pro.db")
    if os.path.exists(db):
        os.remove(db)
    os.makedirs(os.path.dirname(db), exist_ok=True)
    rodar([mvnw(reg), "-B", "-q", "flyway:migrate", "-Dflyway.configFiles=" + os.path.join("flyway", "flyway-pro.conf"),
           "--errors"], cwd=reg, env=env)

    etapa("Compilando calculadora do regime regular")
    rodar([mvnw(reg), "-B", "-q", "-DskipTests", "package"], cwd=reg, env=env)
    sn = pastas["simples"]
    etapa("Compilando calculadora do Simples Nacional")
    rodar([mvnw(sn), "-B", "-q", "-DskipTests", "package"], cwd=sn, env=env)

    etapa("Compilando gerador de DANFSe (danfse-lote)")
    dn = pastas["danfse"]
    destino_cmd = os.path.join(dn, "cmd", "danfse-lote")
    os.makedirs(destino_cmd, exist_ok=True)
    shutil.copy(os.path.join(RAIZ, "motores-src", "danfse-lote", "main.go"), destino_cmd)
    exe = "danfse-lote.exe" if WIN else "danfse-lote"
    env_go = dict(env, CGO_ENABLED="0", GOTOOLCHAIN=env.get("GOTOOLCHAIN", "auto"))
    rodar(["go", "build", "-trimpath", "-ldflags", "-s -w", "-o", os.path.join(a.trabalho, exe), "./cmd/danfse-lote"],
          cwd=dn, env=env_go)

    # ---- montagem
    etapa("Montando pasta motores/")
    if os.path.exists(a.saida):
        shutil.rmtree(a.saida)
    os.makedirs(os.path.join(a.saida, "calculadora", "db"))
    shutil.copy(db, os.path.join(a.saida, "calculadora", "db"))
    shutil.copy(os.path.join(reg, "target", "api-regime-geral.jar"), os.path.join(a.saida, "regime.jar"))
    shutil.copy(os.path.join(sn, "target", "api-simples-nacional.jar"), os.path.join(a.saida, "simples.jar"))
    shutil.copy(os.path.join(a.trabalho, exe), os.path.join(a.saida, exe))
    os.makedirs(os.path.join(a.saida, "licencas"))
    for nome, p in pastas.items():
        if os.path.exists(os.path.join(p, "LICENSE")):
            shutil.copy(os.path.join(p, "LICENSE"), os.path.join(a.saida, "licencas", f"LICENSE-{nome}.txt"))

    etapa("Gerando Java mínimo (jlink)")
    rodar([os.path.join(java_home, "bin", "jlink"), "--add-modules", MODULOS_JRE, "--strip-debug", "--no-man-pages",
           "--no-header-files", "--compress=zip-6", "--output", os.path.join(a.saida, "jre")], env=env)

    def versao_pom(p):
        import re
        txt = open(os.path.join(p, "pom.xml"), encoding="utf-8").read()
        txt = re.sub(r"<parent>.*?</parent>", "", txt, flags=re.S)
        return re.search(r"<version>([^<]+)</version>", txt).group(1)

    with open(os.path.join(a.saida, "VERSOES.txt"), "w", encoding="utf-8") as f:
        f.write("Motores oficiais da Receita Federal (licença MIT) usados pela Calculadora da Reforma\n\n")
        f.write(f"Calculadora de Tributos - Regime Regular  {versao_pom(reg)}  commit {lock['regime']}\n")
        f.write(f"Calculadora de Tributos - Simples Nacional {versao_pom(sn)}  commit {lock['simples']}\n")
        f.write(f"DANFSe Service (danfse-lote)               commit {lock['danfse']}\n")
    print(open(os.path.join(a.saida, "VERSOES.txt"), encoding="utf-8").read())


if __name__ == "__main__":
    main()
