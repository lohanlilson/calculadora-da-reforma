"""Gera o executável e o instalador da Calculadora da Reforma.

  python build.py              executável + instalador (precisa da pasta motores/ e do Inno Setup 6)
  python build.py --publicar   também gera NOTAS.md (texto da Release do GitHub)

A pasta motores/ é montada antes por: python tools/montar_motores.py
A versão vem de reforma/__init__.py (__version__). Saída na pasta Saida/.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(ROOT, "dist", "CalculadoraDaReforma")
BUILD = os.path.join(ROOT, "build")
SAIDA = os.path.join(ROOT, "Saida")


def meta():
    src = open(os.path.join(ROOT, "reforma", "__init__.py"), encoding="utf-8").read()
    return dict(re.findall(r'^(\w+)\s*=\s*"([^"]*)"', src, re.M))


def etapa(msg):
    print(f"\n=== {msg} ===", flush=True)


def arquivo_versao(ver):
    m = meta()
    t = tuple(([int(x) for x in re.findall(r"\d+", ver)] + [0] * 4)[:4])
    conteudo = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('041604B0', [
    StringStruct('CompanyName', '{m["AUTHOR"]}'),
    StringStruct('LegalCopyright', '© 2026 {m["AUTHOR"]} - {m["EMAIL"]}'),
    StringStruct('FileDescription', 'Calculadora da Reforma - CBS, IBS e IS'),
    StringStruct('FileVersion', '{ver}'),
    StringStruct('InternalName', 'CalculadoraDaReforma'),
    StringStruct('OriginalFilename', 'CalculadoraDaReforma.exe'),
    StringStruct('ProductName', 'Calculadora da Reforma'),
    StringStruct('ProductVersion', '{ver}')])]),
    VarFileInfo([VarStruct('Translation', [0x0416, 1200])])]
)"""
    os.makedirs(BUILD, exist_ok=True)
    caminho = os.path.join(BUILD, "version_info.txt")
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(conteudo)
    return caminho


def pyinstaller(ver):
    etapa(f"Gerando executável (versão {ver})")
    sep = ";" if os.name == "nt" else ":"
    excluir = ["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
               "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtMultimedia", "PySide6.QtCharts", "PySide6.QtPdf",
               "PySide6.QtSql", "PySide6.QtNetwork", "PySide6.QtOpenGL"]
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
           "--name", "CalculadoraDaReforma", "--icon", os.path.join(ROOT, "assets", "reforma.ico"),
           "--version-file", arquivo_versao(ver),
           "--add-data", f"{os.path.join(ROOT, 'assets')}{sep}assets",
           "--distpath", "dist", "--workpath", os.path.join("build", "pyi"), "--specpath", "build"]
    for m in excluir:
        cmd += ["--exclude-module", m]
    cmd.append(os.path.join(ROOT, "main.py"))
    subprocess.run(cmd, cwd=ROOT, check=True)


def copiar_motores():
    etapa("Copiando motores oficiais")
    origem = os.path.join(ROOT, "motores")
    if not os.path.exists(os.path.join(origem, "regime.jar")):
        sys.exit("ERRO: pasta motores/ incompleta. Rode antes: python tools/montar_motores.py")
    destino = os.path.join(DIST, "motores")
    shutil.rmtree(destino, ignore_errors=True)
    shutil.copytree(origem, destino)
    for nome in ("LICENSE", "AVISOS.md"):
        if os.path.exists(os.path.join(ROOT, nome)):
            shutil.copy(os.path.join(ROOT, nome), DIST)


def achar_iscc():
    cands = [shutil.which("ISCC"), shutil.which("iscc")]
    for env in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            cands += [os.path.join(base, "Inno Setup 6", "ISCC.exe"),
                      os.path.join(base, "Programs", "Inno Setup 6", "ISCC.exe")]
    return next((c for c in cands if c and os.path.exists(c)), None)


def instalador(ver):
    etapa("Gerando instalador")
    exe = achar_iscc()
    if not exe:
        sys.exit("\nERRO: Inno Setup 6 não encontrado. Instale em https://jrsoftware.org/isdl.php e rode de novo.")
    m = meta()
    subprocess.run([exe, f"/DAppVersion={ver}", f"/DSourceDir={DIST}", f"/DAppPublisher={m['AUTHOR']}",
                    f"/DAppEmail={m['EMAIL']}", os.path.join(ROOT, "installer", "reforma.iss")],
                   cwd=os.path.join(ROOT, "installer"), check=True)


def notas(ver):
    txt = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    m = re.search(rf"^##\s*\[?{re.escape(ver)}\]?.*?$(.*?)(?=^##\s|\Z)", txt, re.M | re.S)
    corpo = (m.group(1).strip() if m else "") or "Melhorias e correções."
    versoes = os.path.join(ROOT, "motores", "VERSOES.txt")
    if os.path.exists(versoes):
        corpo += "\n\n```\n" + open(versoes, encoding="utf-8").read().strip() + "\n```"
    return corpo


def publicar(ver):
    etapa("Gerando notas da Release")
    with open(os.path.join(SAIDA, "NOTAS.md"), "w", encoding="utf-8") as f:
        f.write(notas(ver) + f"\n\n**Download:** `Calculadora-da-Reforma-Setup.exe` (Windows 10 ou 11, 64 bits).\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sem-instalador", action="store_true")
    ap.add_argument("--publicar", action="store_true")
    a = ap.parse_args()
    ver = meta()["__version__"]
    shutil.rmtree(SAIDA, ignore_errors=True)
    os.makedirs(SAIDA, exist_ok=True)
    pyinstaller(ver)
    copiar_motores()
    if not a.sem_instalador:
        instalador(ver)
        if a.publicar:
            publicar(ver)
    etapa("Concluído")
    print(r"Executável:  dist\CalculadoraDaReforma\CalculadoraDaReforma.exe")
    for f in sorted(os.listdir(SAIDA)):
        print(f"Saída:       Saida\\{f}")


if __name__ == "__main__":
    main()
