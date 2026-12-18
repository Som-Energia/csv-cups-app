# CSV CUPS App

Aplicacio web amb FastAPI per pujar fitxers CSV o ZIP molt grans, processar-los en segon pla i consultar dades per `cups`.

## Que fa

- pujada de fitxers a disc per streaming
- processament asyncron amb `RQ` i `Redis`
- persistencia a `PostgreSQL`
- upsert de dades PS per `cups`
- upsert de consums per `cups + periode`
- UI web per cercar CUPS, veure imports i inspeccionar registres
- API HTTP per pujar fitxers i consultar l'estat dels jobs

## Stack

- Python 3.12
- FastAPI
- Uvicorn
- SQLAlchemy 2
- PostgreSQL
- Redis
- RQ
- Jinja2
- Docker Compose

Dependencias Python actuals:

```text
fastapi==0.115.0
uvicorn[standard]==0.30.6
SQLAlchemy==2.0.35
Jinja2==3.1.6
python-multipart==0.0.32
psycopg2-binary==2.9.9
redis==5.0.8
rq==1.16.2
requests==2.32.5
```

## Estructura del projecte

```text
.
├── app/
│   ├── main.py                # API i pagines HTML
│   ├── models.py              # Models SQLAlchemy
│   ├── schemas.py             # Schemas Pydantic
│   ├── database.py            # Engine, sessions i init DB
│   ├── settings.py            # Config per variables d'entorn
│   ├── constants.py           # Capcaleres CSV i etiquetes UI
│   ├── jobs.py                # Cua RQ i connexio Redis
│   ├── services/importer.py   # Logica d'importacio, splitting i upsert
│   ├── templates/             # HTML server-side
│   └── static/                # CSS i JS
├── migrations/                # SQL manual per evolucionar esquema/indexos
├── storage/uploads/           # Fitxers pujats i chunks temporals
├── Dockerfile
├── docker-compose.yml
├── worker.py                  # Entry point del worker
└── README.md
```

## Arquitectura

Flux principal:

1. L'usuari puja un CSV o ZIP a `POST /api/uploads`.
2. L'app desa el fitxer a `UPLOAD_DIR`.
3. L'app crea un `import_job` i l'encola a Redis.
4. El `worker` consumeix el job.
5. Si el fitxer es gran, es divideix en chunks.
6. Cada chunk es processa i fa upsert a PostgreSQL.
7. La UI i l'API consulten l'estat del job i les dades persistides.

Components:

- `app`: servidor web i API
- `worker`: processament en segon pla
- `postgres`: persistencia de `import_jobs`, `import_job_chunks`, `records` i `record_consumptions`
- `redis`: backend de cua

## Formats d'importacio suportats

L'aplicacio suporta PS, consums i autoconsum, detectats per les capcaleres exactes del CSV.

### Format PS

Registre principal per punt de subministrament. Fa upsert sobre la taula `records` amb clau unica `cups`.

Capcaleres exactes:

```text
codigoEmpresaDistribuidora,nombreEmpresaDistribuidora,cups,referenciaCatastralPS,XPS,YPS,HusoPS,BandaPS,PaisPS,codigoProvinciaPS,desProvinciaPS,codigoMunicipioPS,desMunicipioPS,PoblacionPS,desPoblacionPS,codigoPostalPS,tipoViaPS,viaPS,numFincaPS,duplicadorFincaPS,escaleraPS,pisoPS,puertaPS,tipoAclaradorFincaPS,aclaradorFincaPS,fechaAltaSuministro,codigoTarifaATREnVigor,codigoSegmentoCargoEnVigor,codigoTensionV,potenciaMaximaBIEW,potenciaMaximaAPMW,codigoClasificacionPS,tipoControDelPotencia,tipoPerfilConsumo,valorDerechosExtensionW,valorDerechosAccesoW,codigoPropiedadEquipoMedida,codigoPropiedadICP,potenciasContratadasEnWP1,potenciasContratadasEnWP2,potenciasContratadasEnWP3,potenciasContratadasEnWP4,potenciasContratadasEnWP5,potenciasContratadasEnWP6,fechaUltimoMovimientoContrato,fechaUltimoCambioComercializador,cambioComercializadorEnCurso,codigoComercializadorVigente,fechaUltimoCambioAgregadorIndependiente,cambioAgregadorIndependienteEnCurso,codigoAgregadorIndependienteVigente,fechaLimiteDerechosReconocidos,fechaUltimaLectura,suspensionSuminstroImpago,tipoPersona,tipoIdTitular,idTitular,nombreTitular,apellido1Titular,apellido2Titular,PaisTitular,codigoProvinciaTitular,desProvinciaTitular,codigoMunicipioTitular,desMunicipioTitular,PoblacionTitular,desPoblacionTitular,codigoPostalTitular,tipoViaTitular,viaTitular,numFincaTitular,duplicadorFincaTitular,escaleraTitular,pisoTitular,puertaTitular,tipoAclaradorFincaTitular,aclaradorFincaTitular,esViviendaHabitual,codigoLecturaRemota,codigoFasesEquipoMedida,acogimientoAutoconsumo,aplicacionBonoSocial,suministroEsencial,cnae,codigoTipoContrato,codigoPeriodicidadFacturacion,codigoBIE,fechaEmisionBIE,fechaCaducidadBIE,codigoAPM,fechaEmisionAPM,fechaCaducidadAPM,relacionTransformacionIntensidad,codigoModoControlPotencia,potenciaCGPW,codigoDHEquipoDeMedida,codigoAccesibilidadContador,codigoPSContratable,motivoEstadoNoContratable,codigoTensionMedida,codigoClaseExpediente,codigoMotivoExpediente,codigoTipoSuministro
```

### Format de consums

Registre periodic de consum. Fa upsert sobre `record_consumptions` amb clau unica `cups + fechaInicioMesConsumo + fechaFinMesConsumo`.

Els imports només actualitzen registres existents quan alguna dada funcional ha canviat. Les files idèntiques conserven `uploaded_at` i no incrementen el comptador d'actualitzacions.

Capcaleres exactes:

```text
cups,fechaInicioMesConsumo,fechaFinMesConsumo,codigoTarifaATR,consumoEnergiaActivaEnWhP1,consumoEnergiaActivaEnWhP2,consumoEnergiaActivaEnWhP3,consumoEnergiaActivaEnWhP4,consumoEnergiaActivaEnWhP5,consumoEnergiaActivaEnWhP6,consumoEnergiaReactivaInductivaEnVArhP1,consumoEnergiaReactivaInductivaEnVArhP2,consumoEnergiaReactivaInductivaEnVArhP3,consumoEnergiaReactivaInductivaEnVArhP4,consumoEnergiaReactivaInductivaEnVArhP5,consumoEnergiaReactivaInductivaEnVArhP6,consumoEnergiaReactivaCapacitivaEnVArhP1,consumoEnergiaReactivaCapacitivaEnVArhP2,consumoEnergiaReactivaCapacitivaEnVArhP3,consumoEnergiaReactivaCapacitivaEnVArhP4,consumoEnergiaReactivaCapacitivaEnVArhP5,consumoEnergiaReactivaCapacitivaEnVArhP6,potenciaDemandadaEnWP1,potenciaDemandadaEnWP2,potenciaDemandadaEnWP3,potenciaDemandadaEnWP4,potenciaDemandadaEnWP5,potenciaDemandadaEnWP6,codigoDHEquipoDeMedida,codigoTipoLectura
```

### Format d'autoconsum

Coeficients de repartiment, amb capçaleres `cau,fechaInicioReparto,cups,horaCoeficienteVariableReparto,coeficienteReparto`. Fa upsert a `record_autoconsumos` per `cau + fechaInicioReparto + cups + horaCoeficienteVariableReparto`.

## Configuracio

Variables d'entorn suportades:

| Variable | Default | Descripcio |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg2://csvapp:csvapp@localhost:5432/csvapp` | Connexio SQLAlchemy a PostgreSQL |
| `REDIS_URL` | `redis://localhost:6379/0` | Connexio Redis per a la cua |
| `APP_VERSION` | `1.0.3` | Versio mostrada al footer de la UI |
| `UPLOAD_DIR` | `storage/uploads` sota el projecte | Directori persistent de pujades |
| `IMPORT_CHUNK_SIZE` | `5000` | Files per lot d'upsert |
| `IMPORT_SPLIT_ROWS` | `50000` | Files per chunk quan es divideix un import gran |
| `UPLOAD_CHUNK_SIZE` | `8388608` | Mida de lectura en bytes durant la pujada |

Variables realment critiques en produccio:

- `DATABASE_URL`
- `REDIS_URL`
- `UPLOAD_DIR`

## Sincronització automàtica amb SIPS / CNMC

El servei opcional `sips-sync` consulta les publicacions, descarrega les noves i crea jobs al mateix pipeline Redis/RQ que les pujades manuals. No cal pujar els fitxers a mà.

### Alta i activació

Cal tenir l'alta SIPS aprovada per la CNMC i una **Consumer Key / Consumer Secret vigents amb permís de descàrrega**, el NIF de l'empresa i l'identificador del procediment autoritzat. No són dades públiques: el programa no tramita l'alta ni eludeix l'autorització.

1. Copia `.env.example` a `.env` i omple `SIPS_CONSUMER_KEY`, `SIPS_CONSUMER_SECRET`, `SIPS_NIF_EMPRESA` i `SIPS_PROCEDURE_ID`. El [catàleg públic CNMC](https://api.cnmc.gob.es/catalogo/v1/procedimientos) identifica SIPS electricitat amb **`2`** i gas amb `3`; aquesta app suporta electricitat. Les credencials han d'estar autoritzades per al procediment.
2. Si la credencial ofereix diversos tipus, configura `SIPS_FILE_TYPES` amb els valors exactes de `tipoFichero` que vulguis importar. El catàleg de CNMC els anomena `nombrecorto`.
3. Arrenca **també els workers**:

```bash
chmod 600 .env
docker compose --profile sips up -d --build
docker compose logs -f sips-sync
```

La consulta s'executa en arrencar i després de cada `SIPS_POLL_SECONDS` (una hora per defecte). El perfil és optatiu perquè una instal·lació sense credencials segueixi funcionant igual. `docker compose stop sips-sync` atura les consultes sense interrompre els imports encolats.

| Variable | Default | Ús |
| --- | --- | --- |
| `APP_ENV` | `production` | Entorn: `production` o `testing`; testing limita les descàrregues SIPS a Balears |
| `SIPS_API_URL` | `https://api.cnmc.gob.es` | Origen HTTPS; preproducció: `https://apipre.cnmc.gob.es` |
| `SIPS_CONSUMER_KEY` | buit | Clau OAuth2 autoritzada |
| `SIPS_CONSUMER_SECRET` | buit | Secret OAuth2; no guardar a Git |
| `SIPS_CONSUMER_SECRET_FILE` | buit | Fitxer de secret muntat dins del contenidor; té preferència sobre l'anterior |
| `SIPS_NIF_EMPRESA` | buit | NIF vinculat a la credencial |
| `SIPS_PROCEDURE_ID` | buit | Identificador del procediment SIPS autoritzat |
| `SIPS_FILE_TYPES` | buit | Llista separada per comes; buida consulta tots els CSV/ZIP del procediment |
| `SIPS_POLL_SECONDS` | `3600` | Espera entre passades (mínim 10 segons) |
| `SIPS_START_AFTER_MONTH` | buit | Límit inferior exclusiu `YYYY-MM`, opcional; es combina amb el mes més recent importat |
| `SIPS_MAX_DOWNLOAD_BYTES` | `53687091200` | Límit per fitxer comprimit: 50 GiB |
| `SIPS_MAX_UNPACKED_BYTES` | `536870912000` | Límit descomprimit per fitxer: 500 GiB |

En producció, és preferible muntar el secret com a fitxer de només lectura (`SIPS_CONSUMER_SECRET_FILE=/run/secrets/cnmc_secret`) mitjançant Docker secrets o Kubernetes Secret; la configuració Compose base no munta aquest fitxer per tu. Només `sips-sync` necessita credencials CNMC. Comparteix **el mateix `DATABASE_URL`, `REDIS_URL` i `UPLOAD_DIR`** entre `app`, `worker` i `sips-sync`, amb permisos de lectura/escriptura adequats (fitxers nous 0600, directoris SIPS 0700; mateix UID o ACL explícita). No exposis l'aplicació sense control d'accés: tracta dades confidencials i l'API actual no incorpora autenticació.

Sense Docker, exporta les variables i executa `python sips_sync.py` com a servei supervisat. També es pot fer una passada des de cron amb `python sips_sync.py --once` (codi de sortida 1 si falla; `importing` vol dir que els workers encara treballen). No cal cap scheduler RQ addicional. En Kubernetes utilitza la mateixa imatge amb `python sips_sync.py`, o un CronJob amb `--once`, sempre amb el volum compartit.

### Testing només amb Balears

Configura `APP_ENV=testing` al `.env` del desplegament de proves, o exporta-la si executes Python directament. Compose la transmet a `app`, `worker` i `sips-sync`. Sense aquesta variable es manté `production`; altres valors provoquen un error d'arrencada.

- En testing només s'admeten fitxers amb el token `balear` o `baleares` al nom, sense distingir majúscules i separat per guions, guions baixos o altres signes. Exemple: `202610_SIPS2_PS_ELECTRICIDAD_balear.zip`. No s'utilitzen els noms dels directoris.
- El filtre s'aplica abans de calcular el mes disponible i abans de descarregar o crear jobs. Els noms desconeguts, inclosos ZIP generals que només identifiquin Balears dins dels membres, s'exclouen: no es descarrega tot com a alternativa. Confirma la nomenclatura amb els fitxers reals oferts per CNMC.
- Els pendents exclosos sense jobs passen a `skipped`, encara que fossin `selected` o `download_failed`. Les fonts locals es conserven. Els jobs ja creats continuen; atura i revisa la cua abans de canviar l'entorn d'una instal·lació existent. Els registres `skipped` no es readmeten automàticament en tornar a producció.
- Producció conserva els filtres actuals de tipus i mes. Les pujades manuals no tenen cap restricció territorial nova. El filtre selecciona fitxers pel nom, no verifica la província de cada fila.

Utilitza BD, Redis/cua i emmagatzematge **separats dels de producció**. `APP_ENV` no aïlla recursos, no elimina dades prèvies i no canvia `SIPS_API_URL` ni les credencials. Els imports manuals completats continuen participant en el càlcul del mes de tall. Les dades reals de Balears també són confidencials.

Els logs indiquen `SIPS environment=testing`, el nombre de fitxers admesos i exclosos, i un avís si no hi ha cap fitxer identificat com a Balears.

### Només mesos nous, no l'històric

Es compara el **mes de les dades del nom del fitxer**, no `fechaDisponibilidad` de CNMC ni la data de pujada. Es reconeixen prefixos `YYYYMM`, `YYYYMMDD`, `YYYY-MM`, `YYYY-MM-DD` i `YYYY_MM_DD`.

- Amb imports existents: es pren el mes més recent dels imports manuals completats sense errors i dels fitxers SIPS carregats correctament. Només s'admeten fitxers de mesos **estrictament posteriors**. Exemple: si ja tens `202609_...`, només octubre de 2026 en endavant.
- Sense imports previs: només el mes més recent disponible; mai tot l'històric.
- Si hi ha imports però no se'n pot deduir el mes, la sincronització s'atura sense descarregar. Configura `SIPS_START_AFTER_MONTH=2026-09` (exemple) amb el mes real que ja tens. Un valor anterior no fa retrocedir un mes conegut a la BD.
- Els fitxers remots amb un nom sense mes recognoscible s'ignoren amb un avís; no se n'endevina el període a partir de la data de publicació.
- S'admeten tots els fitxers del nou mes abans d'encolar-los, i es completen també els pendents del mateix lot. Un UUID nou d'un mes que ja està carregat no dispara una reimportació ni una correcció automàtica.

Els pendents històrics sense jobs creats per versions anteriors queden en estat `skipped`. Els jobs **ja encolats** no es cancel·len ni es reverteixen automàticament; si tenies activa una versió anterior, atura `sips-sync` i revisa la cua abans d'actualitzar. Les fonts locals de pendents descartats es conserven per a revisió. Els logs mostren el mes de tall (`SIPS selection: after=...`).

### Fiabilitat i seguiment

- OAuth2 `client_credentials`, token reutilitzat fins a la caducitat i una renovació en rebre 401. OAuth 1.0 va ser retirat per la CNMC el 13/10/2026.
- Les peticions s'identifiquen amb `User-Agent: csv-cups-app/<versió> (CNMC SIPS client)`. S'ha reproduït que nginx de CNMC retorna un 403 HTML amb el `python-requests` per defecte, abans de validar les credencials; un 403 en autenticar no demostra que el secret sigui incorrecte. Els errors indiquen la fase (OAuth2, consulta/estat o descàrrega), sense exposar tokens ni respostes sensibles.
- Consulta les metadades de `DISPONIBLE` i `DESCARGADO`: una descàrrega fallida o un altre client poden haver canviat l'estat remot. El filtre mensual s'aplica **abans de descarregar**, també en la primera passada.
- Historial persistent `sips_files`, únic per origen/procediment/empresa/UUID. Els enllaços temporals de descàrrega i els tokens no es desen ni s'escriuen als logs.
- Descàrrega en streaming a `.part`, verificació de bytes i MD5 proporcionats per CNMC i canvi de nom atòmic. MD5 només és la suma de comprovació del protocol; la seguretat del transport és HTTPS amb verificació TLS. No s'envia el token als enllaços de descàrrega, ni se segueixen redireccions ni enllaços a altres orígens.
- ZIP amb múltiples CSV: un `ImportJob` per membre suportat, amb noms locals independents de les rutes del ZIP. No s'extreuen rutes remotes directament.
- Un bloqueig PostgreSQL evita sincronitzadors simultanis. La creació de jobs és transaccional; si Redis falla entre el commit i l'encolat, la passada següent recupera els jobs sense tornar a descarregar ni duplicar-los.
- Fitxers ordenats pel mes de les dades i després per disponibilitat. No es passa al següent fins que tots els jobs de l'anterior acabin sense files rebutjades. Una publicació d'un mes antic apareguda tard s'ignora, encara que tingui data de publicació recent.
- Errors de xarxa/descàrrega/encolat es reintenten a la passada següent. Errors d'importació o formats desconeguts requereixen revisió; no es marquen com a èxit. El ZIP verificat es conserva fins a completar l'import; després s'eliminen els fitxers i es conserva l'historial.

```bash
docker compose --profile sips run --rm sips-sync python sips_sync.py --status
# Retorna receipt, estat, error, membres ignorats i job_ids.
curl http://localhost:8000/api/jobs/123
curl http://localhost:8000/api/jobs/123/chunks
# Després de resoldre la causa (vegeu també /jobs/123):
curl -X POST http://localhost:8000/api/jobs/123/retry-failed-chunks
curl -X POST http://localhost:8000/api/jobs/123/requeue
```

No esborris manualment fonts/chunks d'imports SIPS pendents. Els jobs encallats per una caiguda del worker segueixen utilitzant els mecanismes existents de reencolat; el sincronitzador no força un job que podria continuar executant-se. Si un fitxer pendent caduca a CNMC abans de poder descarregar-lo, cal que CNMC el torni a posar a disposició. Els errors de descàrrega pendents apareixen com a `download_failed` i es reintenten sense haver de readmetre el mes.

**Abast dels formats:** PS d'electricitat, consums i coeficients de repartiment d'autoconsum amb les capçaleres de `app/constants.py`. La descàrrega normalitza només les sis variants de majúscules documentades per CNMC 4.0 (`husoPS`, `bandaPS`, `paisPS`, `poblacionPS`, `paisTitular`, `poblacionTitular`). No s'han afegit models de gas, LOPD, vertits, multicomercialitzador o potències temporals. Els membres no compatibles d'un ZIP consten a `ignored_members`; un fitxer sense cap CSV compatible falla. Els canvis futurs de format es rebutgen, no s'importen amb columnes desplaçades. Manté els upserts actuals: no elimina registres absents d'una publicació ni aplica baixes/oposicions automàticament.

Fonts del contracte implementat:
- [Tràmit SIPS i requisits d'accés](https://sede.cnmc.gob.es/tramites/energia-electricidad-energia-gas/bases-de-datos-de-consumidores-y-puntos-de-suministro)
- [OAuth2 i equivalències de rutes](https://sede.cnmc.gob.es/documentacion/api-publico/metodo-de-autenticacion)
- [Consulta i descàrrega de fitxers](https://sede.cnmc.gob.es/documentacion/api-publico/descarga)

## Executar amb Docker Compose

Arrencada basica:

```bash
docker compose up --build
```

Obre:

```text
http://localhost:8000
```

L'stack local inclou:

- `app`
- `worker`
- `postgres`
- `redis`

El `docker-compose.yml` utilitza una sola imatge per `app` i `worker`, amb comandes diferents:

- `app`: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
- `worker`: `python worker.py`

Important: la imatge Docker ha d'incloure la carpeta `migrations/`, o les migracions SQL pendents no s'aplicaran a l'arrencada. Compose espera que PostgreSQL i Redis estiguin saludables; la creació inicial de taules i les migracions comparteixen un bloqueig PostgreSQL entre app, worker i sincronitzador.

Escalar workers:

```bash
docker compose up --build --scale worker=3
```

## Executar sense Docker

Necessites PostgreSQL i Redis accessibles.

Servidor web:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Worker:

```bash
python worker.py
```

## Desplegament a Harbor / Kubernetes

### Publicar una imatge

L'script `docker_build.sh` publica a `harbor.somenergia.coop/erp/csv-cups-app`.
Cal Docker, Git, Python 3 i una sessio `docker login harbor.somenergia.coop` amb
permis de publicacio al projecte `erp`. No passis secrets com a arguments de l'script.

```bash
# PR 42: publica pr-42-<SHA de 12 caracters> i actualitza testing
./docker_build.sh testing 42

# Release estable: actualitza APP_VERSION al codi i al README
./docker_build.sh release 1.0.5
```

| Mode | Tags a Harbor | Canvia la versio del projecte? |
| --- | --- | --- |
| `testing N` | `pr-N-SHA` i `testing` | No |
| `release X.Y.Z` | `X.Y.Z` i `latest` | Si |

El mode `testing` exigeix l'arbre Git net, inclosos fitxers no seguits i canvis
preparats per commit. Fes commit dels canvis que vols provar abans de publicar;
no incloguis secrets ni fitxers aliens nomes per passar aquesta comprovacio.
El SHA complet queda a la metadada `org.opencontainers.image.revision`.
La versio mostrada per l'app no canvia en aquest mode: identifica la build pel tag,
el digest o la metadada de revisio, no pel footer.

Es construeix una sola imatge directament amb el Dockerfile del projecte, sense
dependre del nom local de Compose. Primer es publica el tag de revisio/versio i,
si te exit, es publica l'alias `testing` o `latest` amb la mateixa imatge.
Els digests apareixen a la sortida de `docker push`. El mode `release` conserva
l'actualitzacio local de versio: revisa i incorpora aquests canvis al flux de
release; si falla la construccio o la publicacio, els canvis locals no es desfan.

A Harbor, `testing` i `latest` han de permetre sobreescriptura. Recomanem protegir
els tags de revisio i versio amb regles d'immutabilitat; el nom amb SHA per si sol
no impedeix sobreescriure una imatge. L'script no configura politiques de Harbor
ni crea tags Git.

### Actualitzar Portainer de testing

El stack pot mantenir `image: harbor.somenergia.coop/erp/csv-cups-app:testing`
per a `app`, `worker` i `sips-sync`. Despres de publicar, cal tornar a descarregar
la imatge i redesplegar els serveis des de Portainer; reiniciar-los no garanteix
que s'actualitzi la imatge. L'script no redesplega ni modifica `APP_ENV` o l'API CNMC.
Coordina l'actualitzacio amb els imports actius abans de recrear workers.

L'ultima publicacio correcta a `testing` determina la imatge disponible per al
seguent desplegament, encara que sigui d'un altre PR. Per tornar enrere pots
seleccionar un tag de revisio conservat; aixo no reverteix migracions ni dades.

### Processos i recursos

La imatge actual ja serveix tant per `app` com per `worker`.

Patro recomanat:

- una sola imatge a Harbor
- un deployment `app`
- un deployment `worker`
- mateix `DATABASE_URL`
- mateix `REDIS_URL`
- mateix volum compartit a `UPLOAD_DIR`

Exemple de variables:

```env
DATABASE_URL=postgresql+psycopg2://usuari:password@postgres.exemple:5432/csvapp
REDIS_URL=redis://redis.exemple:6379/0
UPLOAD_DIR=/app/storage/uploads
```

Important:

- si arranques nomes `app` i no `worker`, els fitxers es pujaran pero no es processaran
- `app` i `worker` han de veure el mateix `UPLOAD_DIR`

## Endpoints

### Salut

```bash
curl http://localhost:8000/health
```

Resposta:

```json
{"status": "ok"}
```

### Pujar un fitxer

Accepta `.csv` i `.zip`.

```bash
curl -X POST http://localhost:8000/api/uploads \
  -F "file=@fitxer.csv"
```

Resposta:

```json
{
  "job_id": 1,
  "status": "queued"
}
```

### Llistar jobs

```bash
curl "http://localhost:8000/api/jobs"
curl "http://localhost:8000/api/jobs?limit=50"
```

### Consultar un job

```bash
curl "http://localhost:8000/api/jobs/1"
```

### Consultar chunks d'un job

```bash
curl "http://localhost:8000/api/jobs/1/chunks"
```

### Reencolar un job

```bash
curl -X POST "http://localhost:8000/api/jobs/1/requeue"
curl -X POST "http://localhost:8000/api/jobs/1/requeue?force=true"
```

### Reintentar chunks fallits

```bash
curl -X POST "http://localhost:8000/api/jobs/1/retry-failed-chunks"
```

### Llistar registres PS

```bash
curl "http://localhost:8000/api/records"
curl "http://localhost:8000/api/records?cups=ES123"
```

### Obtenir un registre PS per CUPS

```bash
curl "http://localhost:8000/api/records/ES123456789"
```

### Obtenir consums d'un CUPS

```bash
curl "http://localhost:8000/api/records/ES123456789/consumptions"
```

## Pagines HTML

- `/`: cercador principal, pujades i llista de jobs recents
- `/records/{cups}`: detall del CUPS amb dades PS i historial de consums
- `/jobs/{job_id}`: detall i seguiment del job

## Model de dades

Taules principals:

- `import_jobs`: seguiment de cada pujada
- `import_job_chunks`: seguiment dels chunks quan un job es divideix
- `records`: dades PS per `cups`
- `record_consumptions`: historial de consum per `cups` i periode

Estats de job:

- `queued`
- `splitting`
- `processing`
- `partial_failed`
- `completed`
- `failed`

## Migrations i esquema

El projecte manté els canvis incrementals de BD a `migrations/*.sql` i ara els executa automaticament a startup.

El flux actual de `init_db()` es:

```python
Base.metadata.create_all(bind=engine)
run_pending_migrations(engine)
```

Aixo vol dir:

- `create_all()` crea taules si no existeixen
- les migracions SQL pendents s'apliquen automaticament en ordre pel nom del fitxer
- cada migracio aplicada es registra a la taula `schema_migrations`
- en reinicis posteriors no es tornen a executar les migracions ja registrades
- `app` i `worker` es coordinen amb `pg_advisory_lock` per evitar carreres quan arrenquen alhora

Si desplegues sobre una base ja existent, vigila especialment que els SQLs de `migrations/` segueixin sent idempotents o versionats correctament.

## Operacio i verificacio

Validar el `compose`:

```bash
docker compose config
```

Comprovar salut:

```bash
curl http://localhost:8000/health
```

## Limitacions i gotchas

- no hi ha suite de tests automatitzada al repo avui
- hi ha fitxers `.pyc` i dades sota `storage/` dins del workspace
- sense `worker` no hi ha processament en segon pla
- sense volum compartit entre `app` i `worker`, els chunks poden fallar
- els CSV s'han de correspondre exactament amb una de les dues capcaleres suportades

## Fitxers clau

- `app/main.py`: API, UI i flux de pujada
- `app/services/importer.py`: splitting, deteccio de format i upserts
- `app/models.py`: model relacional
- `app/constants.py`: formats d'importacio i etiquetes
- `app/settings.py`: configuracio d'entorn
- `app/jobs.py`: cua Redis/RQ
- `worker.py`: processador de fons
- `docker-compose.yml`: stack local i escalat de workers
