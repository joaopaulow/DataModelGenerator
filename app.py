"""
DataModel Generator - Interface Gráfica
Totvs Pricing
"""

import json
import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, font, messagebox, scrolledtext, ttk
from pathlib import Path

# Garante que o diretório do script está no path para importar generate e patch_field
_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE))

import generate as gen_module
import patch_field as patch_module

# ─────────────────────────────────────────────────────────────────────────────
# CONSTANTES
# ─────────────────────────────────────────────────────────────────────────────
DEFAULT_PROJECT_ROOT = r"C:\Git\cross-pricing\Backend\Totvs.Pricing"
APP_TITLE = "Totvs Pricing — DataModel Generator"
DARK_BG   = "#1e1e2e"
PANEL_BG  = "#2a2a3e"
ACCENT    = "#7c6af7"
ACCENT2   = "#56b6c2"
SUCCESS   = "#4ec94e"
ERROR     = "#e06c75"
TEXT_FG   = "#cdd6f4"
MONO_FG   = "#a6e3a1"
ENTRY_BG  = "#313244"
BORDER    = "#45475a"

NEW_DM_PLACEHOLDER = """{
  "dmName": "dmpricenovo",
  "entityName": "NovoDm",
  "tableName": "prc_dmNovo",
  "carolResourceConst": "DMPRICENOVO",
  "addToAsEnumerable": true,
  "fields": [
    {
      "name": "Code",
      "carolJsonProperty": "pricecodigo",
      "csharpType": "long",
      "columnName": "codigo",
      "columnType": "BIGINT",
      "isRequired": true,
      "isUniqueKey": true
    },
    {
      "name": "Description",
      "carolJsonProperty": "pricedescricao",
      "csharpType": "string",
      "columnName": "descricao",
      "columnType": "VARCHAR(500)",
      "isRequired": false,
      "isUniqueKey": false
    }
  ],
  "uniqueIndexFields": ["Code"]
}"""

ADD_FIELD_PLACEHOLDER = """{
  "entityName": "NomeDmExistente",
  "fields": [
    {
      "name": "NewField",
      "carolJsonProperty": "pricecamponovo",
      "csharpType": "string",
      "columnName": "campoNovo",
      "columnType": "VARCHAR(300)",
      "isRequired": false,
      "isUniqueKey": false
    }
  ]
}"""


# ─────────────────────────────────────────────────────────────────────────────
# REDIRECT DE STDOUT PARA O WIDGET
# ─────────────────────────────────────────────────────────────────────────────
class WidgetLogger:
    def __init__(self, widget: scrolledtext.ScrolledText):
        self.widget = widget

    def write(self, msg: str):
        self.widget.configure(state="normal")
        # Coloração por prefixo
        if "[OK]" in msg:
            tag = "ok"
        elif "[ERR]" in msg or "ERRO" in msg:
            tag = "err"
        elif "[SKIP]" in msg:
            tag = "skip"
        elif "[DRY]" in msg:
            tag = "dry"
        elif "===" in msg or "---" in msg or ">>>" in msg:
            tag = "header"
        else:
            tag = "normal"
        self.widget.insert(tk.END, msg, tag)
        self.widget.see(tk.END)
        self.widget.configure(state="disabled")

    def flush(self):
        pass


# ─────────────────────────────────────────────────────────────────────────────
# APLICAÇÃO PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1100x780")
        self.minsize(900, 650)
        self.configure(bg=DARK_BG)

        self._setup_styles()
        self._build_ui()

    # ── Estilos ──────────────────────────────────────────────────────────────

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("TNotebook",
                         background=DARK_BG, borderwidth=0)
        style.configure("TNotebook.Tab",
                         background=PANEL_BG, foreground=TEXT_FG,
                         padding=[18, 6], font=("Segoe UI", 10, "bold"))
        style.map("TNotebook.Tab",
                  background=[("selected", ACCENT)],
                  foreground=[("selected", "#ffffff")])

        style.configure("TFrame", background=DARK_BG)
        style.configure("TLabel", background=DARK_BG, foreground=TEXT_FG,
                         font=("Segoe UI", 9))
        style.configure("TEntry", fieldbackground=ENTRY_BG, foreground=TEXT_FG,
                         insertcolor=TEXT_FG, borderwidth=1)
        style.configure("TButton",
                         background=ACCENT, foreground="#ffffff",
                         font=("Segoe UI", 10, "bold"),
                         borderwidth=0, padding=[12, 6])
        style.map("TButton",
                  background=[("active", "#9b8bf9"), ("disabled", BORDER)])

        style.configure("Secondary.TButton",
                         background=PANEL_BG, foreground=TEXT_FG,
                         font=("Segoe UI", 9),
                         borderwidth=1, padding=[8, 4])
        style.map("Secondary.TButton",
                  background=[("active", ENTRY_BG)])

        style.configure("DryRun.TButton",
                         background="#4a4a6a", foreground=TEXT_FG,
                         font=("Segoe UI", 10, "bold"),
                         borderwidth=0, padding=[12, 6])
        style.map("DryRun.TButton",
                  background=[("active", "#5a5a7a")])

    # ── Layout principal ─────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Cabeçalho ────────────────────────────────────────────────────────
        header = tk.Frame(self, bg=PANEL_BG, height=56)
        header.pack(fill=tk.X, side=tk.TOP)
        header.pack_propagate(False)

        tk.Label(header, text="⚡  Totvs Pricing · DataModel Generator",
                 bg=PANEL_BG, fg=TEXT_FG,
                 font=("Segoe UI", 14, "bold")).pack(side=tk.LEFT, padx=20, pady=12)

        # ── Linha de configuração (project root) ─────────────────────────────
        cfg_frame = tk.Frame(self, bg=DARK_BG)
        cfg_frame.pack(fill=tk.X, padx=16, pady=(10, 0))

        tk.Label(cfg_frame, text="Project Root:", bg=DARK_BG, fg=TEXT_FG,
                 font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)

        self.var_root = tk.StringVar(value=DEFAULT_PROJECT_ROOT)
        entry_root = tk.Entry(cfg_frame, textvariable=self.var_root,
                              bg=ENTRY_BG, fg=TEXT_FG, insertbackground=TEXT_FG,
                              relief=tk.FLAT, font=("Consolas", 9),
                              highlightbackground=BORDER, highlightthickness=1)
        entry_root.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(8, 6))

        ttk.Button(cfg_frame, text="📁 Browse",
                   style="Secondary.TButton",
                   command=self._browse_root).pack(side=tk.LEFT)

        # ── Notebook (abas) ───────────────────────────────────────────────────
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=16, pady=10)

        self._build_tab_new_dm()
        self._build_tab_add_field()

        # ── Log / Saída ───────────────────────────────────────────────────────
        log_frame = tk.Frame(self, bg=DARK_BG)
        log_frame.pack(fill=tk.BOTH, expand=False, padx=16, pady=(0, 12))

        log_header = tk.Frame(log_frame, bg=PANEL_BG)
        log_header.pack(fill=tk.X)
        tk.Label(log_header, text="📋  Saída", bg=PANEL_BG, fg=TEXT_FG,
                 font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT, padx=10, pady=4)
        ttk.Button(log_header, text="Limpar", style="Secondary.TButton",
                   command=self._clear_log).pack(side=tk.RIGHT, padx=6, pady=3)

        self.log_widget = scrolledtext.ScrolledText(
            log_frame, height=12,
            bg="#11111b", fg=TEXT_FG,
            font=("Consolas", 9),
            relief=tk.FLAT,
            state="disabled",
            wrap=tk.WORD
        )
        self.log_widget.pack(fill=tk.BOTH, expand=True)

        # Tags de cor no log
        self.log_widget.tag_config("ok",     foreground=SUCCESS)
        self.log_widget.tag_config("err",    foreground=ERROR)
        self.log_widget.tag_config("skip",   foreground="#89b4fa")
        self.log_widget.tag_config("dry",    foreground="#fab387")
        self.log_widget.tag_config("header", foreground=ACCENT2,
                                   font=("Consolas", 9, "bold"))
        self.log_widget.tag_config("normal", foreground=TEXT_FG)

        self._logger = WidgetLogger(self.log_widget)

    # ── Aba: Novo DataModel ───────────────────────────────────────────────────

    def _build_tab_new_dm(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="➕  Novo DataModel")

        # Instrução
        tk.Label(tab,
                 text="Cole o JSON de configuração do novo DataModel abaixo.",
                 bg=DARK_BG, fg=TEXT_FG, font=("Segoe UI", 9)).pack(
                     anchor=tk.W, padx=12, pady=(10, 2))

        # Toolbar JSON
        toolbar = tk.Frame(tab, bg=DARK_BG)
        toolbar.pack(fill=tk.X, padx=12, pady=(0, 4))

        ttk.Button(toolbar, text="📂 Abrir JSON", style="Secondary.TButton",
                   command=lambda: self._load_json(self.txt_new_dm)).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(toolbar, text="🔄 Exemplo", style="Secondary.TButton",
                   command=lambda: self._set_text(self.txt_new_dm, NEW_DM_PLACEHOLDER)).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(toolbar, text="✅ Validar JSON", style="Secondary.TButton",
                   command=lambda: self._validate_json(self.txt_new_dm)).pack(side=tk.LEFT)

        # Editor JSON
        self.txt_new_dm = scrolledtext.ScrolledText(
            tab, bg=ENTRY_BG, fg=MONO_FG, insertbackground=TEXT_FG,
            font=("Consolas", 10), relief=tk.FLAT,
            highlightbackground=BORDER, highlightthickness=1
        )
        self.txt_new_dm.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 8))
        self._set_text(self.txt_new_dm, NEW_DM_PLACEHOLDER)

        # Botões de ação
        btn_frame = tk.Frame(tab, bg=DARK_BG)
        btn_frame.pack(fill=tk.X, padx=12, pady=(0, 10))

        ttk.Button(btn_frame, text="🔍  Pré-visualizar (Dry Run)",
                   style="DryRun.TButton",
                   command=lambda: self._run_new_dm(dry_run=True)).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Button(btn_frame, text="⚡  Aplicar",
                   command=lambda: self._run_new_dm(dry_run=False)).pack(side=tk.LEFT)

        # Nota migração
        tk.Label(tab,
                 text="💡 Após aplicar, execute no PMC:  "
                      "Add-Migration <Nome>TenantMigration -c PostgreSqlTenantContext -O Migrations/SchemaTenant",
                 bg=DARK_BG, fg="#89b4fa", font=("Segoe UI", 8)).pack(
                     anchor=tk.W, padx=12, pady=(0, 6))

    # ── Aba: Adicionar Campo ──────────────────────────────────────────────────

    def _build_tab_add_field(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="🔧  Adicionar Campo (DM existente)")

        tk.Label(tab,
                 text="Informe o entityName do DM existente e os novos campos a adicionar.",
                 bg=DARK_BG, fg=TEXT_FG, font=("Segoe UI", 9)).pack(
                     anchor=tk.W, padx=12, pady=(10, 2))

        toolbar = tk.Frame(tab, bg=DARK_BG)
        toolbar.pack(fill=tk.X, padx=12, pady=(0, 4))

        ttk.Button(toolbar, text="📂 Abrir JSON", style="Secondary.TButton",
                   command=lambda: self._load_json(self.txt_add_field)).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(toolbar, text="🔄 Exemplo", style="Secondary.TButton",
                   command=lambda: self._set_text(self.txt_add_field, ADD_FIELD_PLACEHOLDER)).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(toolbar, text="✅ Validar JSON", style="Secondary.TButton",
                   command=lambda: self._validate_json(self.txt_add_field)).pack(side=tk.LEFT)

        self.txt_add_field = scrolledtext.ScrolledText(
            tab, bg=ENTRY_BG, fg=MONO_FG, insertbackground=TEXT_FG,
            font=("Consolas", 10), relief=tk.FLAT,
            highlightbackground=BORDER, highlightthickness=1
        )
        self.txt_add_field.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 8))
        self._set_text(self.txt_add_field, ADD_FIELD_PLACEHOLDER)

        btn_frame = tk.Frame(tab, bg=DARK_BG)
        btn_frame.pack(fill=tk.X, padx=12, pady=(0, 10))

        ttk.Button(btn_frame, text="🔍  Pré-visualizar (Dry Run)",
                   style="DryRun.TButton",
                   command=lambda: self._run_add_field(dry_run=True)).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Button(btn_frame, text="⚡  Aplicar",
                   command=lambda: self._run_add_field(dry_run=False)).pack(side=tk.LEFT)

        tk.Label(tab,
                 text="💡 Após aplicar, execute no PMC:  "
                      "Add-Migration <Nome>TenantMigration -c PostgreSqlTenantContext -O Migrations/SchemaTenant",
                 bg=DARK_BG, fg="#89b4fa", font=("Segoe UI", 8)).pack(
                     anchor=tk.W, padx=12, pady=(0, 6))

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _browse_root(self):
        path = filedialog.askdirectory(
            title="Selecione a raiz do projeto Totvs.Pricing",
            initialdir=self.var_root.get()
        )
        if path:
            self.var_root.set(path.replace("/", "\\"))

    def _load_json(self, widget: scrolledtext.ScrolledText):
        path = filedialog.askopenfilename(
            title="Abrir JSON",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            initialdir=str(_HERE)
        )
        if path:
            with open(path, encoding="utf-8") as f:
                content = f.read()
            self._set_text(widget, content)

    def _set_text(self, widget: scrolledtext.ScrolledText, text: str):
        widget.configure(state="normal")
        widget.delete("1.0", tk.END)
        widget.insert("1.0", text)

    def _validate_json(self, widget: scrolledtext.ScrolledText) -> dict | None:
        raw = widget.get("1.0", tk.END).strip()
        try:
            data = json.loads(raw)
            messagebox.showinfo("JSON válido", "✅ JSON válido!")
            return data
        except json.JSONDecodeError as e:
            messagebox.showerror("JSON inválido", f"❌ Erro no JSON:\n{e}")
            return None

    def _clear_log(self):
        self.log_widget.configure(state="normal")
        self.log_widget.delete("1.0", tk.END)
        self.log_widget.configure(state="disabled")

    def _parse_json_from_widget(self, widget: scrolledtext.ScrolledText) -> dict | None:
        raw = widget.get("1.0", tk.END).strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError as e:
            messagebox.showerror("JSON inválido", f"❌ Erro ao interpretar JSON:\n{e}")
            return None

    def _validate_project_root(self) -> str | None:
        root = self.var_root.get().strip()
        if not root or not os.path.isdir(root):
            messagebox.showerror("Project Root inválido",
                                 f"❌ Diretório não encontrado:\n{root}")
            return None
        return root

    # ── Execução: Novo DM ─────────────────────────────────────────────────────

    def _run_new_dm(self, dry_run: bool):
        data = self._parse_json_from_widget(self.txt_new_dm)
        if data is None:
            return
        root = self._validate_project_root()
        if root is None:
            return

        label = "DRY RUN" if dry_run else "APLICANDO"
        self._log_header(f"[ {label} ] Novo DataModel: {data.get('entityName', '?')}")

        def task():
            old_stdout = sys.stdout
            sys.stdout = self._logger
            try:
                cfg = gen_module.DataModelConfig(
                    dmName=data["dmName"],
                    entityName=data["entityName"],
                    tableName=data["tableName"],
                    carolResourceConst=data["carolResourceConst"],
                    addToAsEnumerable=data.get("addToAsEnumerable", True),
                    fields=[gen_module.DmField(**f) for f in data["fields"]],
                    uniqueIndexFields=data.get("uniqueIndexFields",
                                               [data["fields"][0]["name"]] if data["fields"] else []),
                )
                generator = gen_module.CodeGenerator(cfg, root, dry_run=dry_run)
                generator.run()
                if not dry_run:
                    self.after(0, lambda: messagebox.showinfo(
                        "Concluído",
                        f"✅ DataModel '{data['entityName']}' gerado com sucesso!\n\n"
                        f"Arquivos criados: {len(generator.created_files)}\n"
                        f"Arquivos modificados: {len(generator.modified_files)}\n\n"
                        f"Próximo passo: execute a migration no PMC."
                    ))
            except Exception as e:
                print(f"\n  [ERR]  {e}\n")
                self.after(0, lambda: messagebox.showerror("Erro", f"❌ {e}"))
            finally:
                sys.stdout = old_stdout

        threading.Thread(target=task, daemon=True).start()

    # ── Execução: Adicionar Campo ─────────────────────────────────────────────

    def _run_add_field(self, dry_run: bool):
        data = self._parse_json_from_widget(self.txt_add_field)
        if data is None:
            return
        root = self._validate_project_root()
        if root is None:
            return

        label = "DRY RUN" if dry_run else "APLICANDO"
        entity = data.get("entityName", "?")
        self._log_header(f"[ {label} ] Adicionar Campo → {entity}")

        def task():
            old_stdout = sys.stdout
            sys.stdout = self._logger
            try:
                fields = [gen_module.DmField(**f) for f in data["fields"]]
                patcher = patch_module.FieldPatcher(entity, fields, root, dry_run=dry_run)
                patcher.run()
                if not dry_run:
                    self.after(0, lambda: messagebox.showinfo(
                        "Concluído",
                        f"✅ Campos adicionados em '{entity}' com sucesso!\n\n"
                        f"Arquivos modificados: {len(patcher.modified_files)}\n\n"
                        f"Próximo passo: execute a migration no PMC."
                    ))
            except Exception as e:
                print(f"\n  [ERR]  {e}\n")
                self.after(0, lambda: messagebox.showerror("Erro", f"❌ {e}"))
            finally:
                sys.stdout = old_stdout

        threading.Thread(target=task, daemon=True).start()

    def _log_header(self, msg: str):
        self._logger.write(f"\n{'─'*60}\n  {msg}\n{'─'*60}\n")


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = App()
    app.mainloop()
