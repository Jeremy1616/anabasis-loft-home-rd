# Meta HMAC Verification — Verificar Webhooks de WhatsApp en n8n

Meta firma cada webhook con HMAC-SHA256 usando tu App Secret. Sin verificar esta firma, cualquiera puede enviar POSTs falsos simulando ser WhatsApp y disparar tu sistema.

## Obtener el META_APP_SECRET

1. Ir a **developers.facebook.com** → tu app de Anabasis
2. Menú izquierdo: **Configuración → Básica**
3. Buscar el campo **"Clave secreta de la app"** (App Secret)
4. Clic en **"Mostrar"** → ingresar tu password de Facebook → copiar el valor

Este es el `META_APP_SECRET` que va en las variables de entorno de Railway (donde corre n8n).

## Configuración del nodo en n8n

El nodo Webhook Trigger de n8n NO verifica firmas por defecto. Hay que añadir un nodo **Function** justo después del Webhook Trigger, antes de cualquier otra cosa.

### Estructura del workflow

```
[Webhook Trigger] → [Function: Verify Meta Signature] → [resto del workflow]
                                    ↓ (si falla)
                              [Stop and Error]
```

### Código del nodo Function

```javascript
// Nodo Function en n8n: "Verify Meta Signature"
// Posición: justo después del Webhook Trigger
// Si la firma es inválida, lanza error y detiene el workflow.

const crypto = require('crypto');

const appSecret = $env.META_APP_SECRET;
if (!appSecret) {
  throw new Error('META_APP_SECRET no configurado en variables de entorno');
}

// n8n nos da el body parseado y el raw. Necesitamos el RAW para verificar.
// El raw está en el headerData del webhook si configuraste "rawBody: true"
const inputData = $input.first();
const rawBody = inputData.binary?.body 
  ? inputData.binary.body.data.toString('utf8')
  : JSON.stringify(inputData.json);

const signature = inputData.headers?.['x-hub-signature-256'];

if (!signature) {
  throw new Error('Sin firma de Meta — request rechazado');
}

if (!signature.startsWith('sha256=')) {
  throw new Error('Formato de firma inválido');
}

const receivedSig = signature.split('=')[1];
const expectedSig = crypto
  .createHmac('sha256', appSecret)
  .update(rawBody, 'utf8')
  .digest('hex');

// Comparación constante en tiempo (resistente a timing attacks)
const receivedBuf = Buffer.from(receivedSig, 'hex');
const expectedBuf = Buffer.from(expectedSig, 'hex');

if (receivedBuf.length !== expectedBuf.length) {
  throw new Error('Firma de longitud incorrecta');
}

if (!crypto.timingSafeEqual(receivedBuf, expectedBuf)) {
  throw new Error('Firma de Meta inválida — request rechazado');
}

// Firma válida — pasar al siguiente nodo
return $input.all();
```

## Configurar el Webhook Trigger para recibir el raw body

Para que el código de arriba funcione, el nodo Webhook Trigger debe estar configurado así:

- **HTTP Method**: POST
- **Path**: `whatsapp` (o el que prefieras)
- **Response Mode**: "Last Node"
- **Options → Raw Body**: ✅ activado (CRÍTICO)
- **Options → Response Code**: 200

Sin "Raw Body" activado, n8n parsea el JSON y se pierden los bytes exactos que Meta firmó. La verificación SIEMPRE va a fallar.

## El handshake de verificación inicial (GET request)

Cuando configurás el webhook en Meta, primero Meta hace un **GET** request para verificar que el endpoint es tuyo. Esto es DIFERENTE de los webhooks normales (que son POST) y NO requiere firma HMAC.

Añadir antes del nodo Function un nodo **IF** que separe GET de POST:

```
[Webhook Trigger]
    ↓
[IF: method == "GET"]
    ↓ (true: handshake inicial)            ↓ (false: webhook normal)
[Respond with hub.challenge]    [Function: Verify Meta Signature]
                                         ↓
                                  [resto del workflow]
```

El nodo "Respond with hub.challenge":

```javascript
// Verificar el verify_token y devolver el hub.challenge
const verifyToken = $env.META_VERIFY_TOKEN;
const receivedToken = $input.first().query['hub.verify_token'];
const challenge = $input.first().query['hub.challenge'];

if (receivedToken !== verifyToken) {
  throw new Error('Verify token incorrecto');
}

// Meta espera que devolvamos el challenge en texto plano
return [{ json: { response: challenge } }];
```

## Variables de entorno en Railway

En el servicio de n8n en Railway, configurar:

```env
META_APP_SECRET=<de_Meta_Developers_Configuracion_Basica>
META_VERIFY_TOKEN=<string_aleatorio_que_inventaste>
```

El `META_VERIFY_TOKEN` lo inventás vos — es el que también configurás en Meta Developers cuando registrás el webhook URL. Solo se usa durante el handshake inicial.

El `META_APP_SECRET` viene de Meta — no lo podés inventar, te lo da Meta.

## Test de la verificación

```bash
# 1. POST sin firma — debe fallar
curl -X POST https://tu-railway-url/webhook/whatsapp \
  -H "Content-Type: application/json" \
  -d '{"test": "data"}'
# Esperado: error 500 con "Sin firma de Meta"

# 2. POST con firma inválida — debe fallar
curl -X POST https://tu-railway-url/webhook/whatsapp \
  -H "Content-Type: application/json" \
  -H "X-Hub-Signature-256: sha256=fake_signature_12345" \
  -d '{"test": "data"}'
# Esperado: error 500 con "Firma de longitud incorrecta"

# 3. GET handshake con token correcto — debe responder challenge
curl "https://tu-railway-url/webhook/whatsapp?hub.mode=subscribe&hub.verify_token=TU_VERIFY_TOKEN&hub.challenge=test12345"
# Esperado: 200 con body "test12345"
```

## Cuándo se ejecuta esta verificación

- ✅ Cada mensaje entrante de WhatsApp (POST de Meta)
- ✅ Cada cambio de status (entregado, leído, etc.)
- ❌ El GET inicial de configuración (ese va por otro path)
- ❌ Requests internos entre nodos de n8n (esos no pasan por el webhook)
