# DataModel Generator - Totvs Pricing

Ferramenta para geração automática de todos os arquivos necessários ao adicionar um novo DataModel da Carol ao projeto Totvs Pricing.

## Como usar

### 1. Instalar dependências

```bash
pip install jinja2
```

### 2. Criar o arquivo JSON de entrada

Crie um arquivo JSON descrevendo o novo DataModel. Exemplo:

```json
{
  "dmName": "dmpricenovodm",
  "entityName": "NovoDm",
  "tableName": "prc_dmNovoDm",
  "carolResourceConst": "DMPRICENOVODM",
  "addToAsEnumerable": true,
  "fields": [
    {
      "name": "Code",
      "carolJsonProperty": "pricecodigo",
      "csharpType": "string",
      "columnName": "codigo",
      "columnType": "VARCHAR(300)",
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
}
```

### Campos do JSON

| Campo | Descrição | Exemplo |
|---|---|---|
| `dmName` | Nome do DataModel na Carol (minúsculas) | `"dmpricenovodm"` |
| `entityName` | Nome da entidade em PascalCase (prefixo dos arquivos gerados) | `"NovoDm"` |
| `tableName` | Nome da tabela no banco de dados | `"prc_dmNovoDm"` |
| `carolResourceConst` | Nome da constante em maiúsculas | `"DMPRICENOVODM"` |
| `addToAsEnumerable` | Se deve adicionar ao método AsEnumerable() | `true` |
| `fields` | Lista de campos do DataModel | ver abaixo |
| `uniqueIndexFields` | Campos que formam o índice único (On clause do Upsert) | `["Code", "Description"]` |

#### Campos de cada field

| Campo | Descrição | Exemplo |
|---|---|---|
| `name` | Nome da propriedade em PascalCase | `"BrandCode"` |
| `carolJsonProperty` | Nome da coluna na Carol (JsonProperty) | `"pricecodmarca"` |
| `csharpType` | Tipo C# da propriedade | `"string"`, `"int"`, `"decimal"`, `"bool"`, `"DateTime?"` |
| `columnName` | Nome da coluna no banco | `"codigoMarca"` |
| `columnType` | Tipo da coluna no banco | `"VARCHAR(300)"`, `"INTEGER"`, `"NUMERIC(18,4)"` |
| `isRequired` | Se a coluna é obrigatória no banco | `true` / `false` |
| `isUniqueKey` | Se faz parte do índice único | `true` / `false` |

### 3. Executar o gerador

```bash
python generate.py --input novo_dm.json --project-root "C:\Git\cross-pricing\Backend\Totvs.Pricing"
```

### 4. O que é gerado

O gerador cria automaticamente os seguintes arquivos e modificações:

1. **Message** - `Totvs.Pricing.Dominio.Dto/RabbitMessages/CarolSubscription/{EntityName}/{EntityName}Message.cs`
2. **ItemMessage** - `Totvs.Pricing.Dominio.Dto/RabbitMessages/CarolSubscription/{EntityName}/{EntityName}ItemMessage.cs`
3. **Dto** - `Totvs.Pricing.Dominio.Dto/Dto/{EntityName}/{EntityName}Dto.cs`
4. **Interface Service** - `Totvs.Pricing.Aplicacao.Interfaces/Services/I{EntityName}Service.cs`
5. **Interface MessageSender** - `Totvs.Pricing.Aplicacao.Interfaces/Message Senders/I{EntityName}MessageSender.cs`
6. **Interface Repository** - `Totvs.Pricing.Infra.Interfaces/SchemaTenant/I{EntityName}Repository.cs`
7. **Entity** - `Totvs.Pricing.Dominio/SchemaTenant/{EntityName}Entity.cs`
8. **AutoMapper Profile** - `Totvs.Pricing.Aplicacao/AutoMapper/{EntityName}/{EntityName}Profile.cs`
9. **Service** - `Totvs.Pricing.Aplicacao/Services/{EntityName}Service.cs`
10. **MessageSender** - `Totvs.Pricing.Aplicacao/Message Senders/{EntityName}MessageSender.cs`
11. **Repository** - `Totvs.Pricing.Infra.PostgreSql/SchemaTenant/{EntityName}Repository.cs`
12. **Map** - `Totvs.Pricing.Infra/SchemaTenant/Mapeamentos/{EntityName}Map.cs`

E modifica os arquivos:

13. `CarolDataModelSubscriptionResource.cs` - adiciona constante e entrada no AsEnumerable()
14. `CloudStorageSubscriberConsumer.cs` - adiciona campo, construtor e case
15. `TenantContext.cs` - adiciona DbSet e mapeamento
16. `AutoMapperConfiguracao.cs` - adiciona Profile
17. `AutoMapperConfigurationCarolDataModels.cs` - adiciona Profile
18. `DependencyInjectionCarolConsumer.cs` - adiciona injeções
19. `DependencyInjectionCarolSubscriber.cs` - adiciona MessageSender

### 5. Após geração

Execute a migration:
```
Add-Migration TenantMigration -c PostgreSqlTenantContext -O Migrations/SchemaTenant
```
