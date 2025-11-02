import json
import re
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
import subprocess
import shutil
import zipfile
import os

DATA_JS = Path(__file__).parent / "data" / "filePaths.js"
DEFAULT_KEYS = ("Android SDK", "Build-tools version", "Platform version", "Output", "Input APK", "Decompiled APK", "Classes Folder", "Keystore File")

def _clean_js_object(text: str) -> str:
    m = re.search(r"\{.*\}", text, flags=re.S)
    obj = m.group(0) if m else "{}"
    obj = re.sub(r"//.*?$|/\*.*?\*/", "", obj, flags=re.M | re.S)
    obj = re.sub(r"'([^'\\]*(?:\\.[^'\\]*)*)'", r'"\1"', obj)
    obj = re.sub(r",\s*([}\]])", r"\1", obj)
    return obj


def load_paths():
    if not DATA_JS.exists():
        return {k: "" for k in DEFAULT_KEYS}
    try:
        text = DATA_JS.read_text(encoding="utf-8")
        cleaned = _clean_js_object(text)
        data = json.loads(cleaned)
        return {k: data.get(k, "") for k in DEFAULT_KEYS}
    except Exception:
        return {k: "" for k in DEFAULT_KEYS}


def save_paths(paths: dict):
    DATA_JS.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(paths, indent=2)
    js = "module.exports = " + payload + ";\n"
    DATA_JS.write_text(js, encoding="utf-8")


class FilePathsUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ACE")
        self.resizable(False, False)
        self.paths = load_paths()
        self.vars = {}
        self.option_menus = {}
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_ui(self):
        frm = tk.Frame(self, padx=10, pady=10)
        frm.pack(fill=tk.BOTH)

        self.entries = {}
        self.buttons = {}
        row = 0
        for key in DEFAULT_KEYS:
            lbl = tk.Label(frm, text=key + ":")
            lbl.grid(row=row, column=0, sticky="w", pady=5)

            if key in ("Build-tools version", "Platform version"):
                var = tk.StringVar(value=self.paths.get(key, ""))
                self.vars[key] = var
                options = [self.paths.get(key, "")] if self.paths.get(key, "") else []
                menu_items = options if options else ["-"]
                om = tk.OptionMenu(frm, var, *menu_items)
                om.grid(row=row, column=1, padx=5, pady=5, sticky="w")
                self.option_menus[key] = om
                open_btn = tk.Button(frm, text="🔎", command=lambda k=key: self.open_path(k))
                open_btn.grid(row=row, column=2, padx=5, pady=5)
            else:
                ent = tk.Entry(frm, width=50)
                ent.grid(row=row, column=1, padx=5, pady=5)
                ent.insert(0, self.paths.get(key, ""))
                self.entries[key] = ent

                if key in ("Android SDK", "Output", "Decompiled APK", "Classes Folder"):
                    btn = tk.Button(frm, text="📁", command=lambda k=key: self.browse(k))
                else:
                    btn = tk.Button(frm, text="📄", command=lambda k=key: self.browse(k))
                btn.grid(row=row, column=2, padx=5, pady=5)
                self.buttons[key] = btn
                open_btn = tk.Button(frm, text="🔎", command=lambda k=key: self.open_path(k))
                open_btn.grid(row=row, column=3, padx=5, pady=5)
                if key == "Output":
                    clear_btn = tk.Button(frm, text="🧹", command=self.clear_output_dir)
                    clear_btn.grid(row=row, column=4, padx=5, pady=5)
            row += 1
            if key == "Input APK":
                or_lbl = tk.Label(frm, text="or")
                or_lbl.grid(row=row, column=1)
                row += 1

        sdk_path = self.paths.get("Android SDK", "")
        if sdk_path:
            self.update_sdk_versions(sdk_path)

    def browse(self, entry_widget):
        key = entry_widget
        if key == "Input APK" or key == "Keystore File":
            initialdir = Path(self.entries[key].get() or ".").parent.as_posix()
            p = filedialog.askopenfilename(title=f"Select {key}", initialdir=initialdir, filetypes=[("All files", "*.*")])
            if p:
                self.entries[key].delete(0, tk.END)
                self.entries[key].insert(0, p)
                if key == "Input APK":
                    self.entries["Decompiled APK"].delete(0, tk.END)
        else:
            initialdir = self.entries[key].get() or None
            p = filedialog.askdirectory(title=f"Select {key}", initialdir=initialdir)
            if p:
                self.entries[key].delete(0, tk.END)
                self.entries[key].insert(0, p)
                if key == "Android SDK":
                    self.update_sdk_versions(p)
                if key == "Decompiled APK":
                    self.entries["Input APK"].delete(0, tk.END)

    def update_sdk_versions(self, sdk_root):
        try:
            sdk_root_p = Path(sdk_root)
            bt_dir = sdk_root_p / "build-tools"
            plat_dir = sdk_root_p / "platforms"
            bt_versions = sorted([d.name for d in bt_dir.iterdir() if d.is_dir()]) if bt_dir.exists() else []
            plat_versions = sorted([d.name for d in plat_dir.iterdir() if d.is_dir()]) if plat_dir.exists() else []
        except Exception:
            bt_versions = []
            plat_versions = []

        self._update_option_menu("Build-tools version", bt_versions)
        self._update_option_menu("Platform version", plat_versions)

    def _update_option_menu(self, key, items):
        if key not in self.vars:
            self.vars[key] = tk.StringVar(value=self.paths.get(key, ""))
        var = self.vars[key]
        menu = None
        om = self.option_menus.get(key)
        if om:
            menu = om["menu"]
            menu.delete(0, "end")
            if not items:
                menu.add_command(label="-", command=lambda v="-": var.set(v))
                var.set("")
            else:
                for it in items:
                    menu.add_command(label=it, command=lambda v=it: var.set(v))
                saved = self.paths.get(key, "")
                if saved in items:
                    var.set(saved)
                else:
                    var.set(items[-1] if items else "")
        else:
            menu_items = items if items else ["-"]
            om = tk.OptionMenu(self, var, *menu_items)
            self.option_menus[key] = om

    def collect(self):
        out = {}
        for k in DEFAULT_KEYS:
            if k in self.vars:
                out[k] = self.vars[k].get().strip()
            else:
                out[k] = self.entries[k].get().strip()
        return out

    def save_now(self):
        paths = self.collect()
        try:
            save_paths(paths)
            print("Saved configuration to", DATA_JS)
        except Exception as e:
            print("Failed to save:", e)

    def _run_cmd(self, cmd, cwd=None):
        printable = " ".join(cmd) if isinstance(cmd, (list, tuple)) else str(cmd)
        print("Running:", printable)
        try:
            subprocess.run(cmd, check=True, cwd=cwd)
            return True
        except FileNotFoundError:
            exe = cmd[0] if isinstance(cmd, (list, tuple)) and cmd else cmd
            print(f"Executable not found: {exe}. Ensure the tool exists or set Android SDK correctly.")
            return False
        except subprocess.CalledProcessError as e:
            print("Command failed:", e)
            return False

    def _resolve_tool(self, name):
        cfg = self.collect()
        android_sdk = cfg.get("Android SDK")
        build_tools = cfg.get("Build-tools version")
        if android_sdk and build_tools:
            cand = Path(android_sdk) / "build-tools" / build_tools
            for nm in (name + ".bat", name + ".exe", name):
                p = cand / nm
                if p.exists():
                    return str(p)
        if android_sdk:
            for rel in ("tools/bin", "tools", "platform-tools"):
                p = Path(android_sdk) / rel / name
                if p.exists():
                    return str(p)
                for ext in (".bat", ".exe"):
                    p2 = Path(android_sdk) / rel / (name + ext)
                    if p2.exists():
                        return str(p2)
        which = shutil.which(name)
        if which:
            return which
        if name == "apktool":
            here = Path(__file__).parent
            for cand_dir in [here, here.parent, Path.cwd()]:
                for candidate in cand_dir.rglob("apktool*.jar"):
                    if candidate.is_file():
                        return ["java", "-jar", str(candidate)]
        return name

    def _select_smali_folders(self, smali_root):
        top = tk.Toplevel(self)
        top.title("Select smali folders to copy")
        sels = {}
        row = 0
        for d in sorted(Path(smali_root).iterdir()):
            if d.is_dir():
                var = tk.BooleanVar(value=False)
                chk = tk.Checkbutton(top, text=d.name, variable=var)
                chk.grid(row=row, column=0, sticky="w")
                sels[d.name] = var
                row += 1
        chosen = []
        def on_ok():
            for name, v in sels.items():
                if v.get():
                    chosen.append(name)
            top.destroy()
        def on_cancel():
            top.destroy()
        ok = tk.Button(top, text="OK", command=on_ok)
        ok.grid(row=row, column=0)
        cancel = tk.Button(top, text="Cancel", command=on_cancel)
        cancel.grid(row=row, column=1)
        self.wait_window(top)
        return chosen

    def build(self):
        cfg = self.collect()
        android_sdk = cfg.get("Android SDK")
        build_tools = cfg.get("Build-tools version")
        platform_ver = cfg.get("Platform version")
        output = Path(cfg.get("Output") or ".")
        input_apk = cfg.get("Input APK")
        input_folder = cfg.get("Decompiled APK")
        classes_folder = cfg.get("Classes Folder")
        keystore = cfg.get("Keystore File")
        working = output / "working"
        working.mkdir(parents=True, exist_ok=True)
        jar_path = working / "classes_jar.jar"
        classes_dex = working / "classes.dex"
        classes_only_apk = working / "classes_only.apk"
        modded_src = working / "modded_src"
        unsigned_apk = working / "unsigned.apk"
        aligned = working / "aligned.apk"
        signed = output / "signed.apk"
        completed_step = 0
        if signed.exists():
            completed_step = 6
        elif aligned.exists():
            completed_step = 5
        elif unsigned_apk.exists():
            completed_step = 4
        elif modded_src.exists():
            completed_step = 3
        elif classes_only_apk.exists():
            completed_step = 2
        elif classes_dex.exists():
            completed_step = 1
        elif jar_path.exists():
            completed_step = 0
        print("Detected completed step:", completed_step)

        if input_apk and not input_folder:
            generated = output / "app_src_from_apk"
            if generated.exists():
                shutil.rmtree(generated)
            apktool_exec = self._resolve_tool("apktool")
            if isinstance(apktool_exec, list):
                cmd = apktool_exec + ["d", "-f", input_apk, "-o", str(generated)]
            else:
                cmd = [apktool_exec, "d", "-f", input_apk, "-o", str(generated)]
            if not self._run_cmd(cmd):
                print("apktool decode failed")
                return
            input_folder = str(generated)
            self.entries["Decompiled APK"].delete(0, tk.END)
            self.entries["Decompiled APK"].insert(0, input_folder)

        if not classes_folder:
            print("No classes folder specified")
            return
        jar_path = working / "classes_jar.jar"
        if not jar_path.exists():
            jar_base = working / "classes_jar"
            jar_zip = shutil.make_archive(str(jar_base), 'zip', root_dir=classes_folder)
            tmp_jar = Path(jar_zip)
            tmp_jar_with_ext = tmp_jar.with_suffix(".jar")
            if tmp_jar_with_ext.exists():
                tmp_jar_with_ext.unlink(missing_ok=True)
            Path(jar_zip).rename(jar_path)
            print("Created jar:", jar_path)
        else:
            print("Reusing existing jar:", jar_path)

        d8_exec = self._resolve_tool("d8")
        if completed_step < 1:
            android_jar = None
            if android_sdk and platform_ver:
                android_jar = Path(android_sdk) / "platforms" / platform_ver / "android.jar"
            if not android_jar or not android_jar.exists():
                print("android.jar not found, aborting d8 step")
                return
            min_api = "".join(filter(str.isdigit, platform_ver)) or "0"
            d8_cmd = [d8_exec, "--release", "--min-api", min_api, "--lib", str(android_jar), "--output", str(working), str(jar_path)] if isinstance(d8_exec, str) else d8_exec + ["--release", "--min-api", min_api, "--lib", str(android_jar), "--output", str(working), str(jar_path)]
            if not self._run_cmd(d8_cmd):
                print("d8 failed")
                return
        else:
            print("Skipping d8 step (already completed)")

        classes_dex = working / "classes.dex"
        if not classes_dex.exists():
            print("d8 did not produce classes.dex after running")
            return
        else:
            print("classes.dex available at", classes_dex)

        classes_only_apk = working / "classes_only.apk"
        if not classes_only_apk.exists():
            with zipfile.ZipFile(classes_only_apk, 'w') as zf:
                zf.write(classes_dex, "classes.dex")
            print("Created classes-only APK:", classes_only_apk)
        else:
            print("Reusing existing classes-only APK:", classes_only_apk)

        modded_src = working / "modded_src"
        apktool_exec = self._resolve_tool("apktool")
        if completed_step < 3:
            if modded_src.exists():
                shutil.rmtree(modded_src)
            if isinstance(apktool_exec, list):
                cmd = apktool_exec + ["d", "-f", str(classes_only_apk), "-o", str(modded_src)]
            else:
                cmd = [apktool_exec, "d", "-f", str(classes_only_apk), "-o", str(modded_src)]
            if not self._run_cmd(cmd):
                print("apktool decode of classes-only apk failed")
                return
        else:
            print("Reusing existing modded_src:", modded_src)

        smali_root = modded_src / "smali"
        selected = []
        if smali_root.exists():
            selected = self._select_smali_folders(smali_root)
        if selected and input_folder:
            for name in selected:
                src = smali_root / name
                dst = Path(input_folder) / "smali" / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                if src.exists():
                    for src_file in src.rglob("*.smali"):
                        rel = src_file.relative_to(src)
                        out_file = dst / rel
                        out_file.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_file, out_file)

        unsigned_apk = working / "unsigned.apk"
        if completed_step < 4:
            if not input_folder:
                print("No input folder available for apktool build")
                return
            if isinstance(apktool_exec, list):
                cmd = apktool_exec + ["b", str(input_folder), "-o", str(unsigned_apk)]
            else:
                cmd = [apktool_exec, "b", str(input_folder), "-o", str(unsigned_apk)]
            if not self._run_cmd(cmd):
                print("apktool build failed")
                return
        else:
            print("Reusing existing unsigned APK:", unsigned_apk)

        zipalign_exec = self._resolve_tool("zipalign")
        aligned = working / "aligned.apk"
        if completed_step < 5:
            zipalign_cmd = [zipalign_exec, "-v", "-p", "4", str(unsigned_apk), str(aligned)] if isinstance(zipalign_exec, str) else zipalign_exec + ["-v", "-p", "4", str(unsigned_apk), str(aligned)]
            if not self._run_cmd(zipalign_cmd):
                print("zipalign failed")
                return
        else:
            print("Reusing existing aligned APK:", aligned)

        apksigner_exec = self._resolve_tool("apksigner")
        signed = output / "signed.apk"
        if completed_step < 6:
            sign_cmd = [apksigner_exec, "sign", "--ks", str(keystore), "--out", str(signed), str(aligned)] if isinstance(apksigner_exec, str) else apksigner_exec + ["sign", "--ks", str(keystore), "--out", str(signed), str(aligned)]
            if not self._run_cmd(sign_cmd):
                print("apksigner failed")
                return
            print("Build process finished. Signed APK at:", signed)
        else:
            print("Signed APK already exists at:", signed)

    def open_path(self, key):
        cfg = self.collect()
        if key in ("Build-tools version", "Platform version"):
            sdk = cfg.get("Android SDK", "")
            ver = cfg.get(key, "")
            if not sdk or not ver:
                return
            if key == "Build-tools version":
                p = Path(sdk) / "build-tools" / ver
            else:
                p = Path(sdk) / "platforms" / ver
            if p.exists():
                self._open_fs_path(p)
            return

        val = cfg.get(key, "")
        if not val:
            return
        p = Path(val)
        if p.exists():
            self._open_fs_path(p)
        else:
            parent = p.parent
            if parent.exists():
                self._open_fs_path(parent)

    def _open_fs_path(self, p: Path):
        try:
            if os.name == "nt":
                if p.is_file():
                    subprocess.run(["explorer", "/select,", str(p)])
                else:
                    os.startfile(str(p))
            else:
                if p.is_dir():
                    subprocess.run(["xdg-open", str(p)])
                else:
                    subprocess.run(["xdg-open", str(p.parent)])
        except Exception as e:
            print("Failed to open", p, e)

    def clear_output_dir(self):
        cfg = self.collect()
        out = cfg.get("Output", "")
        if not out:
            messagebox.showinfo("Clear output", "No output folder configured.")
            return
        p = Path(out)
        if not p.exists() or not p.is_dir():
            messagebox.showinfo("Clear output", "Output folder does not exist.")
            return
        if not messagebox.askyesno("Clear output", f"Delete all files and folders inside:\n{p}\n\nContinue?"):
            return
        try:
            for child in p.iterdir():
                try:
                    if child.is_dir():
                        shutil.rmtree(child)
                    else:
                        child.unlink()
                except Exception as e:
                    print("Failed to remove", child, e)
            print("Cleared output folder:", p)
        except Exception as e:
            print("Failed to clear output folder:", e)

    def on_close(self):
        paths = self.collect()
        try:
            if paths["Decompiled APK"] and paths["Input APK"]:
                paths["Input APK"] = ""
            save_paths(paths)
        except Exception:
            pass
        self.destroy()


if __name__ == "__main__":
    app = FilePathsUI()
    btn_frame = tk.Frame(app)
    btn_frame.pack(pady=(0,10))
    save_btn = tk.Button(btn_frame, text="Save", command=app.save_now)
    save_btn.pack(side=tk.LEFT, padx=5)
    build_btn = tk.Button(btn_frame, text="Build", command=app.build)
    build_btn.pack(side=tk.LEFT, padx=5)
    app.mainloop()