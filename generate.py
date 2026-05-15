"""
DataModel Generator - Totvs Pricing
====================================
Gera automaticamente todos os arquivos C# necessários para adicionar
um novo DataModel da Carol ao projeto Totvs.Pricing, seguindo os padrões
estabelecidos no README do projeto.

Uso:
    python generate.py --input novo_dm.json --project-root "C:\\Git\\cross-pricing\\Backend\\Totvs.Pricing"
    python generate.py --input novo_dm.json  (usa o caminho padrão)
    python generate.py --dry-run --input novo_dm.json  (mostra o que seria feito sem modificar arquivos)
"""

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List


# ==============================================================================
# MODELOS DE DADOS
# ==============================================================================

@dataclass
class DmField:
    name: str               # PascalCase: BrandCode
    carolJsonProperty: str  # carol column: pricecodmarca
    csharpType: str         # string, int, decimal?, bool, DateTime?
    columnName: str         # banco: codigoMarca
    columnType: str         # VARCHAR(300), INTEGER, NUMERIC(18,4)
    isRequired: bool        # required no banco
    isUniqueKey: bool       # parte do índice único


@dataclass
class DataModelConfig:
    dmName: str               # dmpricemarca
    entityName: str           # Brand  → Brand{Entity,Dto,Service,...}
    tableName: str            # prc_dmMarcas
    carolResourceConst: str   # DMPRICEMARCA
    addToAsEnumerable: bool   # incluir no AsEnumerable()
    fields: List[DmField]
    uniqueIndexFields: List[str]  # campos que formam o índice único


def load_config(json_path: str) -> DataModelConfig:
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    fields = [DmField(**fld) for fld in data["fields"]]

    return DataModelConfig(
        dmName=data["dmName"],
        entityName=data["entityName"],
        tableName=data["tableName"],
        carolResourceConst=data["carolResourceConst"],
        addToAsEnumerable=data.get("addToAsEnumerable", True),
        fields=fields,
        uniqueIndexFields=data.get("uniqueIndexFields", [fields[0].name] if fields else []),
    )


# ==============================================================================
# GERADOR
# ==============================================================================

class CodeGenerator:
    def __init__(self, cfg: DataModelConfig, project_root: str, dry_run: bool = False):
        self.cfg = cfg
        self.root = Path(project_root)
        self.dry_run = dry_run
        self.n = cfg.entityName
        self.created_files: List[str] = []
        self.modified_files: List[str] = []
        self.errors: List[str] = []

    # ------------------------------------------------------------------
    # I/O helpers
    # ------------------------------------------------------------------

    def _write(self, path: Path, content: str) -> None:
        if path.exists():
            print(f"  [SKIP]  {path.name}  (já existe)")
            return
        if self.dry_run:
            print(f"  [DRY]   Criaria: {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            self.created_files.append(str(path))
            print(f"  [OK]    Criado: {path}")

    def _patch(self, path: Path, fn) -> None:
        if not path.exists():
            self.errors.append(f"Não encontrado: {path}")
            print(f"  [ERR]   Não encontrado: {path}")
            return
        original = path.read_text(encoding="utf-8")
        patched = fn(original)
        if patched == original:
            print(f"  [SKIP]  Já atualizado: {path.name}")
            return
        if self.dry_run:
            print(f"  [DRY]   Modificaria: {path}")
        else:
            path.write_text(patched, encoding="utf-8")
            self.modified_files.append(str(path))
            print(f"  [OK]    Modificado: {path.name}")

    # ------------------------------------------------------------------
    # Blocos de código reutilizáveis
    # ------------------------------------------------------------------

    def _fields_item_message(self) -> str:
        lines = []
        for f in self.cfg.fields:
            lines.append(f'        [JsonProperty("{f.carolJsonProperty}")]')
            lines.append(f'        public {f.csharpType} {f.name} {{ get; set; }}')
        return "\n".join(lines)

    def _fields_dto(self) -> str:
        lines = []
        for f in self.cfg.fields:
            lines.append(f'        [JsonProperty("{f.carolJsonProperty}")]')
            lines.append(f'        public {f.csharpType} {f.name} {{ get; set; }}')
        return "\n".join(lines)

    def _fields_entity(self) -> str:
        lines = []
        for f in self.cfg.fields:
            lines.append(f'        public {f.csharpType} {f.name} {{ get; set; }}')
        return "\n".join(lines)

    def _fields_map(self) -> str:
        # Tipos value-type não-nullable não aceitam .IsRequired(false) no EF Core.
        # Apenas string e tipos nullable (terminados em '?') podem ser opcionais.
        NULLABLE_CAPABLE = {"string"}
        lines = []
        if self.cfg.uniqueIndexFields:
            idx = ", ".join(f"e.{fn}" for fn in self.cfg.uniqueIndexFields)
            lines.append(f'            builder.HasIndex(e => new {{ {idx} }}).IsUnique();')
            lines.append("")
        for f in self.cfg.fields:
            is_nullable_type = f.csharpType.endswith("?") or f.csharpType in NULLABLE_CAPABLE
            if f.isRequired:
                req = ".IsRequired()"
            elif is_nullable_type:
                req = ".IsRequired(false)"
            else:
                req = ".IsRequired()"
            lines.append(f'            builder.Property(e => e.{f.name})')
            lines.append(f'                .HasColumnName("{f.columnName}")')
            lines.append(f'                .HasColumnType("{f.columnType}")')
            lines.append(f'                {req};')
            lines.append("")
        return "\n".join(lines)

    def _upsert_when_matched(self) -> str:
        lines = []
        for f in self.cfg.fields:
            lines.append(f'                  {f.name} = toInsert.{f.name},')
        lines.append('                  LastModificationTime = DateTime.Now')
        return "\n".join(lines)

    def _on_clause(self) -> str:
        fields_str = ", ".join(f"x.{fn}" for fn in self.cfg.uniqueIndexFields)
        return f"new {{ {fields_str} }}"

    def _lower_first(self, s: str) -> str:
        return s[0].lower() + s[1:] if s else s

    # ------------------------------------------------------------------
    # Geração de novos arquivos
    # ------------------------------------------------------------------

    def gen_message(self):
        n = self.n
        content = (
            f"using Totvs.Pricing.Dominio.Dto.RabbitMessages.CarolSubscription.Base;\n"
            f"\n"
            f"namespace Totvs.Pricing.Dominio.Dto.RabbitMessages.CarolSubscription.{n}\n"
            f"{{\n"
            f"    public class {n}Message : MessageBase\n"
            f"    {{\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Dominio.Dto/RabbitMessages/CarolSubscription/{n}/{n}Message.cs", content)

    def gen_item_message(self):
        n = self.n
        content = (
            f"using Newtonsoft.Json;\n"
            f"using System;\n"
            f"using Totvs.Pricing.Dominio.Dto.RabbitMessages.CarolSubscription.Base;\n"
            f"\n"
            f"namespace Totvs.Pricing.Dominio.Dto.RabbitMessages.CarolSubscription.{n}\n"
            f"{{\n"
            f"    public class {n}ItemMessage : MessageItemBase\n"
            f"    {{\n"
            f"{self._fields_item_message()}\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Dominio.Dto/RabbitMessages/CarolSubscription/{n}/{n}ItemMessage.cs", content)

    def gen_dto(self):
        n = self.n
        content = (
            f"using Newtonsoft.Json;\n"
            f"using System;\n"
            f"using Totvs.Pricing.Dominio.Dto.Carol.Consumer;\n"
            f"using Totvs.Pricing.Dominio.Dto.Dto.DatetimeBaseDto;\n"
            f"\n"
            f"namespace Totvs.Pricing.Dominio.Dto.{n}\n"
            f"{{\n"
            f"    public class {n}Dto : DateTimeBaseDto, ICarolDataModelDto\n"
            f"    {{\n"
            f"        public Guid Id {{ get; set; }}\n"
            f"{self._fields_dto()}\n"
            f"        public string CarolId {{ get; set; }}\n"
            f"        public bool Deleted {{ get; set; }}\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Dominio.Dto/Dto/{n}/{n}Dto.cs", content)

    def gen_iservice(self):
        n = self.n
        content = (
            f"using System.Threading.Tasks;\n"
            f"using Tnf.Messaging;\n"
            f"using Totvs.Pricing.Aplicacao.Interfaces.Carol.Consumer;\n"
            f"using Totvs.Pricing.Aplicacao.Interfaces.Services;\n"
            f"using Totvs.Pricing.Dominio.Dto.{n};\n"
            f"using Totvs.Pricing.Dominio.Dto.RabbitMessages.CarolSubscription.{n};\n"
            f"\n"
            f"namespace Totvs.Pricing.Aplicacao.Interfaces\n"
            f"{{\n"
            f"    public interface I{n}Service : ICarolConsumerService<{n}Dto>, IServiceBase<{n}Dto>\n"
            f"    {{\n"
            f"        Task ExecuteSubscriptionAsync(CloudEvent<{n}Message> message);\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Aplicacao.Interfaces/Services/I{n}Service.cs", content)

    def gen_imessage_sender(self):
        n = self.n
        content = (
            f"using Totvs.Pricing.Aplicacao.Interfaces.Carol.Message.Sender;\n"
            f"\n"
            f"namespace Totvs.Pricing.Aplicacao.Interfaces.Message.Sender\n"
            f"{{\n"
            f"    public interface I{n}MessageSender : ICarolMessageSender\n"
            f"    {{\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Aplicacao.Interfaces/Message Senders/I{n}MessageSender.cs", content)

    def gen_irepository(self):
        n = self.n
        content = (
            f"using System.Threading.Tasks;\n"
            f"using Tnf.Dto;\n"
            f"using Totvs.Pricing.Dominio.Dto.{n};\n"
            f"using Totvs.Pricing.Dominio.Entidades.SchemaTenant;\n"
            f"using Totvs.Pricing.Infra.Interfaces.Carol.Consumer;\n"
            f"\n"
            f"namespace Totvs.Pricing.Infra.Interfaces.SchemaTenant\n"
            f"{{\n"
            f"    public interface I{n}Repository : IRepositoryBase<{n}Entity>, ICarolConsumerRepository<{n}Entity>\n"
            f"    {{\n"
            f"        Task<IListDto<{n}Dto>> GetAll(All{n}Dto requestAllDto);\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Infra.Interfaces/SchemaTenant/I{n}Repository.cs", content)

    def gen_all_dto(self):
        n = self.n
        content = (
            f"using System;\n"
            f"using Tnf.Dto;\n"
            f"\n"
            f"namespace Totvs.Pricing.Dominio.Dto.{n}\n"
            f"{{\n"
            f"    public class All{n}Dto : RequestAllDto\n"
            f"    {{\n"
            f"        public Guid Id {{ get; set; }}\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Dominio.Dto/Dto/{n}/All{n}Dto.cs", content)

    def gen_idapper_repository(self):
        n = self.n
        content = (
            f"using System;\n"
            f"using System.Collections.Generic;\n"
            f"using System.Threading.Tasks;\n"
            f"using Tnf.Dapper.Repositories;\n"
            f"using Totvs.Pricing.Dominio.Entidades.SchemaTenant;\n"
            f"\n"
            f"namespace Totvs.Pricing.Infra.Interfaces.SchemaTenant.Dapper\n"
            f"{{\n"
            f"    public interface I{n}DapperRepository : IDapperRepository<{n}Entity>\n"
            f"    {{\n"
            f"        Task DeleteAsync(IEnumerable<{n}Entity> dtosListDelete, Guid? tenant);\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Infra.Interfaces/SchemaTenant/Dapper/I{n}DapperRepository.cs", content)

    def gen_dapper_repository(self):
        n = self.n
        nl = self._lower_first(n)
        content = (
            f"using System;\n"
            f"using System.Collections.Generic;\n"
            f"using System.Linq;\n"
            f"using System.Threading.Tasks;\n"
            f"using Tnf.Dapper.Repositories;\n"
            f"using Tnf.Repositories;\n"
            f"using Totvs.Pricing.Dominio.Entidades.SchemaTenant;\n"
            f"using Totvs.Pricing.Infra.Interfaces.SchemaTenant.Dapper;\n"
            f"using Totvs.Pricing.Infra.PostgreSql.Commands.Base;\n"
            f"using Totvs.Pricing.Infra.SchemaTenant;\n"
            f"\n"
            f"namespace Totvs.Pricing.Infra.PostgreSql.SchemaTenant.Dapper\n"
            f"{{\n"
            f"    public class {n}DapperRepository : DapperEfRepositoryBase<TenantContext, {n}Entity>, I{n}DapperRepository\n"
            f"    {{\n"
            f"        public {n}DapperRepository(IActiveTransactionProvider activeTransactionProvider) : base(activeTransactionProvider)\n"
            f"        {{}}\n"
            f"\n"
            f"        public async Task DeleteAsync(IEnumerable<{n}Entity> dtosListDelete, Guid? tenant)\n"
            f"        {{\n"
            f"            var table = \"{self.cfg.tableName}\";\n"
            f"            var column = \"CarolId\";\n"
            f"            var idsList = dtosListDelete.Select(x => x.CarolId).ToList();\n"
            f"            var command = BaseCommands.GetDeleteListComnandWhithBinds(tenant.ToString(), table, column);\n"
            f"            await ExecuteAsync(command, new {{ IdList = idsList }});\n"
            f"        }}\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Infra.PostgreSql/SchemaTenant/Dapper/{n}DapperRepository.cs", content)

    def _entity_ctor_params(self) -> str:
        """Gera os parâmetros do construtor parametrizado da Entity."""
        params = ["Guid id"] + [
            f"{f.csharpType} {self._lower_first(f.name)}"
            for f in self.cfg.fields
        ]
        return ",\n            ".join(params)

    def _entity_ctor_assignments(self) -> str:
        """Gera as atribuições do construtor parametrizado da Entity."""
        lines = ["            Id = id;"] + [
            f"            {f.name} = {self._lower_first(f.name)};"
            for f in self.cfg.fields
        ]
        return "\n".join(lines)

    def gen_entity(self):
        n = self.n
        ctor_params = self._entity_ctor_params()
        ctor_assignments = self._entity_ctor_assignments()
        content = (
            f"using System;\n"
            f"using Totvs.Pricing.Dominio.Carol.Consumer;\n"
            f"\n"
            f"namespace Totvs.Pricing.Dominio.Entidades.SchemaTenant\n"
            f"{{\n"
            f"    public class {n}Entity : CarolDataModelEntity, IEntity\n"
            f"    {{\n"
            f"        public Guid Id {{ get; set; }}\n"
            f"        public string CarolId {{ get; set; }}\n"
            f"{self._fields_entity()}\n"
            f"        public DateTime? LastModificationTime {{ get; set; }}\n"
            f"        public DateTime CreationTime {{ get; set; }}\n"
            f"\n"
            f"        public {n}Entity()\n"
            f"        {{\n"
            f"        }}\n"
            f"\n"
            f"        public {n}Entity(\n"
            f"            {ctor_params})\n"
            f"        {{\n"
            f"{ctor_assignments}\n"
            f"        }}\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Dominio/SchemaTenant/{n}Entity.cs", content)

    def gen_automapper_profile(self):
        n = self.n
        content = (
            f"using Mapster;\n"
            f"using Tnf.Mapster.Abstractions;\n"
            f"using Totvs.Pricing.Dominio.Dto.{n};\n"
            f"using Totvs.Pricing.Dominio.Dto.RabbitMessages.CarolSubscription.{n};\n"
            f"using Totvs.Pricing.Dominio.Entidades;\n"
            f"using Totvs.Pricing.Dominio.Entidades.SchemaTenant;\n"
            f"\n"
            f"namespace Totvs.Pricing.Aplicacao.AutoMapper.{n}\n"
            f"{{\n"
            f"    public class {n}Profile : TnfMappingProfile\n"
            f"    {{\n"
            f"        public override void Configure(TypeAdapterConfig config)\n"
            f"        {{\n"
            f"            config.NewConfig<{n}Entity, {n}Dto>()\n"
            f"                .TwoWays();\n"
            f"\n"
            f"            config.NewConfig<{n}ItemMessage, {n}Dto>()\n"
            f"                .TwoWays();\n"
            f"        }}\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Aplicacao/AutoMapper/{n}/{n}Profile.cs", content)

    def gen_service(self):
        n = self.n
        nl = self._lower_first(n)

        content = (
            f"using Microsoft.Extensions.DependencyInjection;\n"
            f"using System;\n"
            f"using System.Collections.Generic;\n"
            f"using System.Linq;\n"
            f"using System.Threading.Tasks;\n"
            f"using Tnf.Messaging;\n"
            f"using Tnf.Notifications;\n"
            f"using Tnf.Runtime;\n"
            f"using Tnf.Runtime.Session;\n"
            f"using Totvs.Pricing.Aplicacao.Carol;\n"
            f"using Totvs.Pricing.Aplicacao.Interfaces;\n"
            f"using Totvs.Pricing.Aplicacao.Interfaces.Services;\n"
            f"using Totvs.Pricing.Dominio.Dto.{n};\n"
            f"using Totvs.Pricing.Dominio.Dto.RabbitMessages.CarolSubscription.{n};\n"
            f"using Totvs.Pricing.Dominio.Entidades.SchemaTenant;\n"
            f"using Totvs.Pricing.Infra.Interfaces.SchemaTenant;\n"
            f"using Totvs.Pricing.Infra.Interfaces.SchemaTenant.Dapper;\n"
            f"\n"
            f"namespace Totvs.Pricing.Aplicacao\n"
            f"{{\n"
            f"    public class {n}Service : CarolConsumerService<{n}Dto>, I{n}Service\n"
            f"    {{\n"
            f"        private readonly ITenantSessionService _tenantSessionService;\n"
            f"        private readonly IServiceProvider _serviceProvider;\n"
            f"        private readonly I{n}Repository _{nl}Repository;\n"
            f"        private readonly I{n}DapperRepository _{nl}DapperRepository;\n"
            f"\n"
            f"        public {n}Service(\n"
            f"            ITenantSessionService tenantService,\n"
            f"            I{n}Repository {nl}Repository,\n"
            f"            INotificationHandler controleNotificacao,\n"
            f"            IServiceProvider serviceProvider,\n"
            f"            I{n}DapperRepository {nl}DapperRepository) : base(controleNotificacao)\n"
            f"        {{\n"
            f"            _tenantSessionService = tenantService;\n"
            f"            _{nl}Repository = {nl}Repository;\n"
            f"            _serviceProvider = serviceProvider;\n"
            f"            _{nl}DapperRepository = {nl}DapperRepository;\n"
            f"        }}\n"
            f"\n"
            f"        public async Task ExecuteSubscriptionAsync(CloudEvent<{n}Message> message)\n"
            f"        {{\n"
            f"            using (var scope = _serviceProvider.CreateScope())\n"
            f"            {{\n"
            f"                var ambientScopeProvider = scope.ServiceProvider.GetRequiredService<IAmbientScopeProvider<SessionOverride>>();\n"
            f"                var sessionOverride = new SessionOverride(message.TenantId, null);\n"
            f"                using (ambientScopeProvider.BeginSessionOverride(sessionOverride))\n"
            f"                {{\n"
            f"                    try\n"
            f"                    {{\n"
            f"                        var entitiesEvent = message.Data.Items.MapTo<IEnumerable<{n}Dto>>();\n"
            f"                        await ConsumeDataModelEventAsync(entitiesEvent, message.TenantId);\n"
            f"                    }}\n"
            f"                    catch (Exception e)\n"
            f"                    {{\n"
            f"                        throw new Exception($\"Tenant: {{message.TenantId}} - Message: {{e.Message}}\");\n"
            f"                    }}\n"
            f"                }}\n"
            f"            }}\n"
            f"        }}\n"
            f"\n"
            f"        public override Task Create(IEnumerable<{n}Dto> dtosListCreate)\n"
            f"        {{\n"
            f"            throw new NotImplementedException();\n"
            f"        }}\n"
            f"\n"
            f"        public override Task DeleteListAsyncEf(IEnumerable<{n}Dto> dtosListDelete)\n"
            f"        {{\n"
            f"            throw new NotImplementedException();\n"
            f"        }}\n"
            f"\n"
            f"        public override async Task DeleteListAsyncDapper(IEnumerable<{n}Dto> dtosListDelete, Guid? tenant)\n"
            f"        {{\n"
            f"            if (dtosListDelete is null || !dtosListDelete.Any())\n"
            f"                return;\n"
            f"\n"
            f"            var entityListToDelete = await _{nl}Repository.GetByEntityList(dtosListDelete.MapTo<IEnumerable<{n}Entity>>());\n"
            f"\n"
            f"            if (entityListToDelete is null || !entityListToDelete.Any())\n"
            f"                return;\n"
            f"\n"
            f"            await _{nl}DapperRepository.DeleteAsync(entityListToDelete, tenant);\n"
            f"        }}\n"
            f"\n"
            f"        public override IEnumerable<{n}Dto> BuildCreateList(IEnumerable<{n}Dto> dtosEventList, IEnumerable<{n}Dto> dtosUpdateList)\n"
            f"        {{\n"
            f"            throw new NotImplementedException();\n"
            f"        }}\n"
            f"\n"
            f"        public override Task<IEnumerable<{n}Dto>> BuildUpdateList(IEnumerable<{n}Dto> dtosList)\n"
            f"        {{\n"
            f"            throw new NotImplementedException();\n"
            f"        }}\n"
            f"\n"
            f"        public override Task Update(IEnumerable<{n}Dto> dtosListUpdate)\n"
            f"        {{\n"
            f"            throw new NotImplementedException();\n"
            f"        }}\n"
            f"\n"
            f"        public override async Task Upsert(IEnumerable<{n}Dto> dtosListUpsert)\n"
            f"        {{\n"
            f"            if (dtosListUpsert == null)\n"
            f"                return;\n"
            f"\n"
            f"            await _{nl}Repository.UpsertAsync(dtosListUpsert.MapTo<IEnumerable<{n}Entity>>());\n"
            f"        }}\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Aplicacao/Services/{n}Service.cs", content)

    def gen_message_sender(self):
        n = self.n
        content = (
            f"using Newtonsoft.Json;\n"
            f"using System;\n"
            f"using System.Collections.Generic;\n"
            f"using System.Threading.Tasks;\n"
            f"using Tnf.Messaging;\n"
            f"using Totvs.Pricing.Aplicacao.Interfaces.Message.Sender;\n"
            f"using Totvs.Pricing.Dominio.Dto.{n};\n"
            f"using Totvs.Pricing.Dominio.Dto.Carol.Subscriber.Webhook;\n"
            f"using Totvs.Pricing.Dominio.Dto.RabbitMessages.CarolSubscription.{n};\n"
            f"\n"
            f"namespace Totvs.Pricing.Aplicacao\n"
            f"{{\n"
            f"    public class {n}MessageSender : I{n}MessageSender\n"
            f"    {{\n"
            f"        private readonly IMessageSender _messageSender;\n"
            f"\n"
            f"        public {n}MessageSender(IMessageSender messageSender)\n"
            f"        {{\n"
            f"            _messageSender = messageSender;\n"
            f"        }}\n"
            f"\n"
            f"        public async Task PublishMessage(SubscriptionWebohookRequestDto request)\n"
            f"        {{\n"
            f"            var itens = new List<{n}ItemMessage>();\n"
            f"\n"
            f"            foreach (var record in request.Records)\n"
            f"            {{\n"
            f"                var item = JsonConvert.DeserializeObject<{n}Dto>(record.MdmGoldenFieldAndValues.ToString());\n"
            f"                item.Deleted = record.MdmDeleted;\n"
            f"\n"
            f"                itens.Add(item.MapTo<{n}ItemMessage>());\n"
            f"            }}\n"
            f"\n"
            f"            var message = new {n}Message\n"
            f"            {{\n"
            f"                Items = itens\n"
            f"            }};\n"
            f"\n"
            f"            var cloudEvent = new CloudEvent<{n}Message>()\n"
            f"            {{\n"
            f"                Type = \"{n}Message\",\n"
            f"                Data = message\n"
            f"            }};\n"
            f"\n"
            f"            await _messageSender.SendAsync(cloudEvent);\n"
            f"        }}\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Aplicacao/Message Senders/{n}MessageSender.cs", content)

    def gen_repository(self):
        n = self.n
        on_clause = self._on_clause()
        when_matched = self._upsert_when_matched()
        content = (
            f"using Microsoft.EntityFrameworkCore;\n"
            f"using System;\n"
            f"using System.Collections.Generic;\n"
            f"using System.Linq;\n"
            f"using System.Threading.Tasks;\n"
            f"using Tnf.Dto;\n"
            f"using Tnf.EntityFrameworkCore;\n"
            f"using Totvs.Pricing.Dominio.Dto.{n};\n"
            f"using Totvs.Pricing.Dominio.Entidades.SchemaTenant;\n"
            f"using Totvs.Pricing.Infra.Interfaces.SchemaTenant;\n"
            f"using Totvs.Pricing.Infra.SchemaTenant;\n"
            f"\n"
            f"namespace Totvs.Pricing.Infra.PostgreSql.SchemaTenant\n"
            f"{{\n"
            f"    public class {n}Repository : AbstractCarolConsumerRepository<TenantContext, {n}Entity>, I{n}Repository\n"
            f"    {{\n"
            f"        public {n}Repository(IDbContextProvider<TenantContext> dbContextProvider) : base(dbContextProvider)\n"
            f"        {{\n"
            f"        }}\n"
            f"\n"
            f"        public async Task InsertAsync(IEnumerable<{n}Entity> dtosListInsert)\n"
            f"        {{\n"
            f"            await base.InsertAsync(dtosListInsert);\n"
            f"            Context.SaveChanges();\n"
            f"        }}\n"
            f"\n"
            f"        public async Task<IListDto<{n}Dto>> GetAll(All{n}Dto requestAllDto)\n"
            f"        {{\n"
            f"            var query = Table.AsQueryable();\n"
            f"            query.Where(x => x.Id == requestAllDto.Id);\n"
            f"            return await query.ToListDtoAsync<{n}Entity, {n}Dto>(requestAllDto);\n"
            f"        }}\n"
            f"\n"
            f"        public async Task DeleteAsync(IEnumerable<{n}Entity> dtosListDelete)\n"
            f"        {{\n"
            f"            Table.RemoveRange(dtosListDelete);\n"
            f"            Context.SaveChanges();\n"
            f"        }}\n"
            f"\n"
            f"        public async Task UpdateAsync(IEnumerable<{n}Entity> dtosListUpdate)\n"
            f"        {{\n"
            f"            Table.UpdateRange(dtosListUpdate);\n"
            f"            Context.SaveChanges();\n"
            f"        }}\n"
            f"\n"
            f"        public async Task UpsertAsync(IEnumerable<{n}Entity> dtosListUpsert)\n"
            f"        {{\n"
            f"            await Table.UpsertRange(dtosListUpsert)\n"
            f"              .On(x => ({on_clause}))\n"
            f"              .WhenMatched((fromDb, toInsert) => new {n}Entity()\n"
            f"              {{\n"
            f"{when_matched}\n"
            f"              }})\n"
            f"              .RunAsync();\n"
            f"        }}\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Infra.PostgreSql/SchemaTenant/{n}Repository.cs", content)

    def gen_map(self):
        n = self.n
        fields_map = self._fields_map()
        content = (
            f"using Microsoft.EntityFrameworkCore;\n"
            f"using Microsoft.EntityFrameworkCore.Metadata.Builders;\n"
            f"using Totvs.Pricing.Dominio.Entidades.SchemaTenant;\n"
            f"\n"
            f"namespace Totvs.Pricing.Infra.SchemaTenant.Mapeamentos\n"
            f"{{\n"
            f"    public sealed class {n}Map : CarolBaseMap<{n}Entity>, IEntityTypeConfiguration<{n}Entity>\n"
            f"    {{\n"
            f"        public override void Configure(EntityTypeBuilder<{n}Entity> builder)\n"
            f"        {{\n"
            f"            base.Configure(builder);\n"
            f"\n"
            f"            builder.ToTable(\"{self.cfg.tableName}\");\n"
            f"\n"
            f"            builder.HasKey(e => e.Id);\n"
            f"            builder.Property(e => e.Id)\n"
            f"                .HasColumnType(\"uuid\")\n"
            f"                .HasDefaultValueSql(\"uuid_generate_v4()\")\n"
            f"                .IsRequired();\n"
            f"\n"
            f"{fields_map}\n"
            f"            builder.Property(e => e.CreationTime)\n"
            f"               .HasColumnName(\"dataCriacao\")\n"
            f"               .HasColumnType(\"TIMESTAMP\")\n"
            f"               .IsRequired();\n"
            f"\n"
            f"            builder.Property(e => e.LastModificationTime)\n"
            f"               .HasColumnName(\"dataUltimaAlteracao\")\n"
            f"               .HasColumnType(\"TIMESTAMP\")\n"
            f"               .IsRequired(false);\n"
            f"        }}\n"
            f"    }}\n"
            f"}}\n"
        )
        self._write(self.root / f"Totvs.Pricing.Infra/SchemaTenant/Mapeamentos/{n}Map.cs", content)

    # ------------------------------------------------------------------
    # Patches em arquivos existentes
    # ------------------------------------------------------------------

    def patch_carol_resource(self):
        path = self.root / "Totvs.Pricing.Dominio.Dto/Resources/CarolDataModelSubscriptionResource.cs"
        const_name = self.cfg.carolResourceConst
        dm_name = self.cfg.dmName

        def fn(text: str) -> str:
            # 1) Adiciona a constante se ainda não existir
            if f'public const string {const_name}' not in text:
                text = text.replace(
                    "        public static IEnumerable<string> AsEnumerable()",
                    f'        public const string {const_name} = "{dm_name}";\n\n        public static IEnumerable<string> AsEnumerable()'
                )

            # 2) Adiciona no array do AsEnumerable() se solicitado
            if self.cfg.addToAsEnumerable and const_name not in text[text.find("AsEnumerable"):]:
                # Percorre linha a linha: encontra "};" que fecha o array e insere antes,
                # garantindo que a linha anterior termine com vírgula.
                lines = text.splitlines(keepends=True)
                new_lines = []
                in_array = False
                inserted = False
                for line in lines:
                    stripped = line.strip()
                    if 'return new[]' in line:
                        in_array = True
                    if in_array and not inserted and stripped == '};':
                        # Garante vírgula na última entrada real (não vazia, não comentário)
                        for j in range(len(new_lines) - 1, -1, -1):
                            prev = new_lines[j].rstrip('\n\r').rstrip()
                            if prev and not prev.strip().startswith('//') and not prev.strip().startswith('/*'):
                                if not prev.endswith(',') and not prev.endswith('{'):
                                    new_lines[j] = new_lines[j].rstrip('\n\r').rstrip() + ',\n'
                                break
                        new_lines.append(f'                {const_name},\n')
                        inserted = True
                        in_array = False
                    new_lines.append(line)
                text = ''.join(new_lines)
            return text

        self._patch(path, fn)

    def patch_tenant_context(self):
        path = self.root / "Totvs.Pricing.Infra/SchemaTenant/TenantContext.cs"
        n = self.n

        def fn(text: str) -> str:
            # 1) DbSet — insere antes do comentário da FK ou do #endregion
            if f'DbSet<{n}Entity>' not in text:
                if "        //public DbSet<ConfigurationSubscriptionFkEntity>" in text:
                    text = text.replace(
                        "        //public DbSet<ConfigurationSubscriptionFkEntity>",
                        f"        public DbSet<{n}Entity> {n}s {{ get; set; }}\n\n        //public DbSet<ConfigurationSubscriptionFkEntity>"
                    )
                else:
                    text = text.replace(
                        "        #endregion",
                        f"        public DbSet<{n}Entity> {n}s {{ get; set; }}\n        #endregion"
                    )

            # 2) ApplyConfiguration
            if f'new {n}Map()' not in text:
                text = text.replace(
                    "            base.OnModelCreating(modelBuilder);",
                    f"            modelBuilder.ApplyConfiguration(new {n}Map());\n            base.OnModelCreating(modelBuilder);"
                )
            return text

        self._patch(path, fn)

    def patch_cloud_storage_consumer(self):
        path = self.root / "Totvs.Pricing.Carol.Subscriber.Queue.Consumer.Api/Consumers/CloudStorageSubscriberConsumer.cs"
        n = self.n
        nl = self._lower_first(n)
        const_name = self.cfg.carolResourceConst

        def fn(text: str) -> str:
            # 1) Using namespace RabbitMessage
            using_rabbit = f"using Totvs.Pricing.Dominio.Dto.RabbitMessages.CarolSubscription.{n};"
            if using_rabbit not in text:
                text = text.replace(
                    "using Totvs.Pricing.Dominio.Dto.Resources;",
                    f"{using_rabbit}\nusing Totvs.Pricing.Dominio.Dto.Resources;"
                )

            # 2) Campo privado readonly
            field_line = f"        private readonly I{n}Service _{nl}Service;"
            if field_line not in text:
                text = text.replace(
                    "        private readonly ICompanyProductService _companyProductService;",
                    f"        private readonly ICompanyProductService _companyProductService;\n{field_line}"
                )

            # 3) Parâmetro do construtor (adiciona após ICompanyProductService companyProductService)
            ctor_param = f"I{n}Service {nl}Service"
            if ctor_param not in text:
                text = text.replace(
                    "ICompanyProductService companyProductService)",
                    f"ICompanyProductService companyProductService, I{n}Service {nl}Service)"
                )

            # 4) Atribuição no construtor
            assign = f"            _{nl}Service = {nl}Service;"
            if assign not in text:
                text = text.replace(
                    "            _companyProductService = companyProductService;",
                    f"            _companyProductService = companyProductService;\n{assign}"
                )

            # 5) Case no switch
            case_block = (
                f"                    case CarolDataModelSubscriptionResource.{const_name}:\n"
                f"                        var cloudEvent{n} = _cloudEventBuilder.BuildCloudEvent<{n}Message, {n}ItemMessage>(request, cloudStoragemessage.TenantId.Value);\n"
                f"                        await _{nl}Service.ExecuteSubscriptionAsync(cloudEvent{n});\n"
                f"                        break;"
            )
            if f"case CarolDataModelSubscriptionResource.{const_name}:" not in text:
                text = text.replace(
                    "                    default:",
                    f"{case_block}\n                    default:"
                )
            return text

        self._patch(path, fn)

    def patch_automapper_configuracao(self):
        path = self.root / "Totvs.Pricing.Aplicacao/AutoMapper/AutoMapperConfiguracao.cs"
        n = self.n

        def fn(text: str) -> str:
            using_line = f"using Totvs.Pricing.Aplicacao.AutoMapper.{n};"
            if using_line not in text:
                text = text.replace(
                    "using Totvs.Pricing.Aplicacao.AutoMapper.Subscrition;",
                    f"using Totvs.Pricing.Aplicacao.AutoMapper.Subscrition;\n{using_line}"
                )
            profile_line = f"                config.AddProfile<{n}Profile>();"
            if profile_line not in text:
                text = text.replace(
                    "                config.AddProfile<SubscriptionProfile>();",
                    f"                config.AddProfile<SubscriptionProfile>();\n{profile_line}"
                )
            return text

        self._patch(path, fn)

    def patch_automapper_carol_datamodels(self):
        path = self.root / "Totvs.Pricing.Aplicacao/AutoMapper/Carol/DataModels/AutoMapperConfigurationCarolDataModels.cs"
        n = self.n

        def fn(text: str) -> str:
            using_line = f"using Totvs.Pricing.Aplicacao.AutoMapper.{n};"
            if using_line not in text:
                text = text.replace(
                    "using Totvs.Pricing.Aplicacao.AutoMapper.CompanyProduct;",
                    f"using Totvs.Pricing.Aplicacao.AutoMapper.CompanyProduct;\n{using_line}"
                )
            profile_line = f"                config.AddProfile<{n}Profile>();"
            if profile_line not in text:
                text = text.replace(
                    "                config.AddProfile<CompanyProductProfile>();",
                    f"                config.AddProfile<CompanyProductProfile>();\n{profile_line}"
                )
            return text

        self._patch(path, fn)

    def patch_dependency_injection_consumer(self):
        path = self.root / "Totvs.Pricing.IoC/DependencyInjectionCarolConsumer.cs"
        n = self.n

        def fn(text: str) -> str:
            block = (
                f"            service.AddScoped<I{n}Repository, {n}Repository>();\n"
                f"            service.AddScoped<I{n}DapperRepository, {n}DapperRepository>();\n"
                f"            service.AddScoped<I{n}Service, {n}Service>();"
            )
            if f"I{n}Repository, {n}Repository" not in text:
                text = text.replace(
                    "            service.AddScoped<IExportService, ExportService>();",
                    f"{block}\n\n            service.AddScoped<IExportService, ExportService>();"
                )
            return text

        self._patch(path, fn)

    def patch_dependency_injection_subscriber(self):
        path = self.root / "Totvs.Pricing.IoC/DependencyInjectionCarolSubscriber.cs"
        n = self.n

        def fn(text: str) -> str:
            line = f"            service.AddScoped<I{n}MessageSender, {n}MessageSender>();"
            if line not in text:
                text = text.replace(
                    "            service.AddScoped<ICompanyProductMessageSender, CompanyProductMessageSender>();",
                    f"            service.AddScoped<ICompanyProductMessageSender, CompanyProductMessageSender>();\n{line}"
                )
            return text

        self._patch(path, fn)

    # ------------------------------------------------------------------
    # Runner principal
    # ------------------------------------------------------------------

    def run(self):
        n = self.n
        print(f"\n{'='*62}")
        print(f"  Gerando DataModel: {n}  (DM Carol: {self.cfg.dmName})")
        print(f"{'='*62}\n")

        print("--- Criando novos arquivos ---")
        self.gen_message()
        self.gen_item_message()
        self.gen_dto()
        self.gen_all_dto()
        self.gen_iservice()
        self.gen_imessage_sender()
        self.gen_irepository()
        self.gen_idapper_repository()
        self.gen_entity()
        self.gen_automapper_profile()
        self.gen_service()
        self.gen_message_sender()
        self.gen_repository()
        self.gen_dapper_repository()
        self.gen_map()

        print("\n--- Modificando arquivos existentes ---")
        self.patch_carol_resource()
        self.patch_tenant_context()
        self.patch_cloud_storage_consumer()
        self.patch_automapper_configuracao()
        self.patch_automapper_carol_datamodels()
        self.patch_dependency_injection_consumer()
        self.patch_dependency_injection_subscriber()

        print(f"\n{'='*62}")
        if self.errors:
            print(f"  ERROS ({len(self.errors)}):")
            for e in self.errors:
                print(f"    - {e}")
        else:
            print(f"  Concluído com sucesso!")
        print(f"  Arquivos criados:     {len(self.created_files)}")
        print(f"  Arquivos modificados: {len(self.modified_files)}")
        print(f"{'='*62}")
        print(f"\n>>> PRÓXIMO PASSO: Execute a migration no Package Manager Console:")
        print(f"    Selecione o projeto: Totvs.Pricing.Infra.PostgreSql")
        print(f"    Add-Migration {n}TenantMigration -c PostgreSqlTenantContext -O Migrations/SchemaTenant")
        print()


# ==============================================================================
# ENTRADA
# ==============================================================================

DEFAULT_PROJECT_ROOT = r"C:\Git\cross-pricing\Backend\Totvs.Pricing"


def main():
    parser = argparse.ArgumentParser(
        description="Gerador de DataModel para Totvs Pricing",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--input", "-i", required=True,
                        help="Caminho para o arquivo JSON de configuração do DataModel")
    parser.add_argument("--project-root", "-r", default=DEFAULT_PROJECT_ROOT,
                        help=f"Raiz do projeto .NET (default: {DEFAULT_PROJECT_ROOT})")
    parser.add_argument("--dry-run", "-d", action="store_true",
                        help="Apenas mostra o que seria feito, sem criar/modificar arquivos")

    args = parser.parse_args()

    if not os.path.isfile(args.input):
        print(f"ERRO: Arquivo JSON não encontrado: {args.input}", file=sys.stderr)
        sys.exit(1)

    if not os.path.isdir(args.project_root):
        print(f"ERRO: Diretório do projeto não encontrado: {args.project_root}", file=sys.stderr)
        sys.exit(1)

    cfg = load_config(args.input)
    gen = CodeGenerator(cfg, args.project_root, dry_run=args.dry_run)
    gen.run()


if __name__ == "__main__":
    main()
