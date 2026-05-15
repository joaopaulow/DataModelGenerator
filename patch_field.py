"""
patch_field.py — Adiciona novos campos a um DataModel da Carol já existente.

Modifica os seguintes arquivos:
  1. {EntityName}ItemMessage.cs        — adiciona propriedades com [JsonProperty]
  2. {EntityName}Dto.cs                — adiciona propriedades com [JsonProperty]
  3. {EntityName}Entity.cs             — adiciona propriedades
  4. {EntityName}Repository.cs         — adiciona campos no WhenMatched do UpsertAsync
  5. {EntityName}Map.cs                — adiciona mapeamentos EF Core

Uso (CLI):
    python patch_field.py --entity Brand --input new_fields.json --project-root "..."

JSON de entrada:
{
  "entityName": "Brand",
  "fields": [
    {
      "name": "IsActive",
      "carolJsonProperty": "priceativo",
      "csharpType": "bool",
      "columnName": "ativo",
      "columnType": "BOOLEAN",
      "isRequired": false,
      "isUniqueKey": false
    }
  ]
}
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List

# Importa o dataclass DmField do generate.py (mesmo diretório)
_HERE = Path(__file__).parent
sys.path.insert(0, str(_HERE))
from generate import DmField


DEFAULT_PROJECT_ROOT = r"C:\Git\cross-pricing\Backend\Totvs.Pricing"


class FieldPatcher:
    def __init__(self, entity_name: str, fields: List[DmField],
                 project_root: str, dry_run: bool = False):
        self.n = entity_name
        self.fields = fields
        self.root = Path(project_root)
        self.dry_run = dry_run
        self.modified_files: List[str] = []
        self.errors: List[str] = []

    # ── I/O helpers ──────────────────────────────────────────────────────────

    def _patch(self, path: Path, fn) -> None:
        if not path.exists():
            self.errors.append(f"Não encontrado: {path}")
            print(f"  [ERR]   Não encontrado: {path}")
            return
        original = path.read_text(encoding="utf-8")
        patched = fn(original)
        if patched == original:
            print(f"  [SKIP]  Sem mudanças necessárias: {path.name}")
            return
        if self.dry_run:
            print(f"  [DRY]   Modificaria: {path}")
        else:
            path.write_text(patched, encoding="utf-8")
            self.modified_files.append(str(path))
            print(f"  [OK]    Modificado: {path.name}")

    # ── Localiza arquivos ─────────────────────────────────────────────────────

    def _find(self, glob: str) -> Path | None:
        results = list(self.root.rglob(glob))
        # Exclui diretórios bin/obj
        results = [p for p in results if "\\bin\\" not in str(p) and "\\obj\\" not in str(p)]
        if not results:
            return None
        return results[0]

    # ── Patches individuais ───────────────────────────────────────────────────

    def patch_item_message(self):
        path = self._find(f"{self.n}ItemMessage.cs")
        if path is None:
            self.errors.append(f"{self.n}ItemMessage.cs não encontrado")
            print(f"  [ERR]   {self.n}ItemMessage.cs não encontrado")
            return

        def fn(text: str) -> str:
            for f in self.fields:
                prop = f'        public {f.csharpType} {f.name} {{ get; set; }}'
                if prop in text:
                    print(f"  [SKIP]  Campo '{f.name}' já existe em ItemMessage")
                    continue
                json_attr = f'        [JsonProperty("{f.carolJsonProperty}")]'
                insert_before = "    }\n}"
                text = text.replace(
                    insert_before,
                    f"{json_attr}\n{prop}\n{insert_before}"
                )
            return text

        self._patch(path, fn)

    def patch_dto(self):
        path = self._find(f"{self.n}Dto.cs")
        if path is None:
            self.errors.append(f"{self.n}Dto.cs não encontrado")
            print(f"  [ERR]   {self.n}Dto.cs não encontrado")
            return

        def fn(text: str) -> str:
            for f in self.fields:
                prop = f'        public {f.csharpType} {f.name} {{ get; set; }}'
                if prop in text:
                    print(f"  [SKIP]  Campo '{f.name}' já existe em Dto")
                    continue
                json_attr = f'        [JsonProperty("{f.carolJsonProperty}")]'
                # Insere antes de CarolId ou de Deleted (campos padrão no final)
                for anchor in ['        public string CarolId',
                                '        public bool Deleted',
                                '    }\n}']:
                    if anchor in text:
                        text = text.replace(
                            anchor,
                            f"{json_attr}\n{prop}\n{anchor}"
                        )
                        break
            return text

        self._patch(path, fn)

    def patch_entity(self):
        path = self._find(f"{self.n}Entity.cs")
        if path is None:
            self.errors.append(f"{self.n}Entity.cs não encontrado")
            print(f"  [ERR]   {self.n}Entity.cs não encontrado")
            return

        def fn(text: str) -> str:
            for f in self.fields:
                prop = f'        public {f.csharpType} {f.name} {{ get; set; }}'
                if prop in text:
                    print(f"  [SKIP]  Campo '{f.name}' já existe em Entity")
                    continue
                # Insere antes de LastModificationTime (campo padrão)
                for anchor in ['        public DateTime? LastModificationTime',
                                '        public DateTime CreationTime',
                                '    }\n}']:
                    if anchor in text:
                        text = text.replace(
                            anchor,
                            f"{prop}\n{anchor}"
                        )
                        break
            return text

        self._patch(path, fn)

    def patch_repository(self):
        path = self._find(f"{self.n}Repository.cs")
        if path is None:
            self.errors.append(f"{self.n}Repository.cs não encontrado")
            print(f"  [ERR]   {self.n}Repository.cs não encontrado")
            return

        def fn(text: str) -> str:
            for f in self.fields:
                assign = f'                  {f.name} = toInsert.{f.name},'
                if assign in text:
                    print(f"  [SKIP]  Campo '{f.name}' já existe em Repository WhenMatched")
                    continue
                # Insere antes de LastModificationTime = DateTime.Now
                text = text.replace(
                    "                  LastModificationTime = DateTime.Now",
                    f"{assign}\n                  LastModificationTime = DateTime.Now"
                )
            return text

        self._patch(path, fn)

    def patch_map(self):
        path = self._find(f"{self.n}Map.cs")
        if path is None:
            self.errors.append(f"{self.n}Map.cs não encontrado")
            print(f"  [ERR]   {self.n}Map.cs não encontrado")
            return

        def fn(text: str) -> str:
            for f in self.fields:
                col_name = f'                .HasColumnName("{f.columnName}")'
                if col_name in text:
                    print(f"  [SKIP]  Campo '{f.name}' já existe em Map")
                    continue
                req = ".IsRequired()" if f.isRequired else ".IsRequired(false)"
                block = (
                    f'            builder.Property(e => e.{f.name})\n'
                    f'                .HasColumnName("{f.columnName}")\n'
                    f'                .HasColumnType("{f.columnType}")\n'
                    f'                {req};\n\n'
                )
                # Insere antes do mapeamento de CreationTime
                for anchor in ['            builder.Property(e => e.CreationTime)',
                                '        }\n    }\n}']:
                    if anchor in text:
                        text = text.replace(anchor, f"{block}{anchor}")
                        break
            return text

        self._patch(path, fn)

    # ── Runner ────────────────────────────────────────────────────────────────

    def run(self):
        n = self.n
        fields_str = ", ".join(f.name for f in self.fields)
        print(f"\n{'='*62}")
        print(f"  Adicionando campos em: {n}  →  [{fields_str}]")
        print(f"{'='*62}\n")

        print("--- Modificando arquivos ---")
        self.patch_item_message()
        self.patch_dto()
        self.patch_entity()
        self.patch_repository()
        self.patch_map()

        print(f"\n{'='*62}")
        if self.errors:
            print(f"  ERROS ({len(self.errors)}):")
            for e in self.errors:
                print(f"    - {e}")
        else:
            print(f"  Concluído com sucesso!")
        print(f"  Arquivos modificados: {len(self.modified_files)}")
        print(f"{'='*62}")
        print(f"\n>>> PRÓXIMO PASSO: Execute a migration no Package Manager Console:")
        print(f"    Selecione o projeto: Totvs.Pricing.Infra.PostgreSql")
        print(f"    Add-Migration {n}AddFieldsTenantMigration -c PostgreSqlTenantContext -O Migrations/SchemaTenant\n")


# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Adiciona campos a um DataModel existente")
    parser.add_argument("--input", "-i", required=True,
                        help="JSON com entityName e fields")
    parser.add_argument("--project-root", "-r", default=DEFAULT_PROJECT_ROOT)
    parser.add_argument("--dry-run", "-d", action="store_true")
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)

    from generate import DmField
    fields = [DmField(**fld) for fld in data["fields"]]
    patcher = FieldPatcher(data["entityName"], fields, args.project_root, args.dry_run)
    patcher.run()


if __name__ == "__main__":
    main()
