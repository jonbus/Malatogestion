/* =========================================================================
   Tienda Malato · adaptador de Cloudflare Workers
   Los ficheros estáticos los sirve Cloudflare; la lógica está en nucleo.js
   y los datos en KV. El mismo núcleo que usa Netlify y el servidor local.
   ========================================================================= */
/* el MISMO nucleo que usan Netlify y el servidor local:
   una sola copia, para que no se queden despistadas */
import nucleo from '../netlify/functions/nucleo.js';

function json(codigo, objeto) {
  return new Response(JSON.stringify(objeto), {
    status: codigo,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store'
    }
  });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    /* todo lo que no es /api/ son ficheros: los sirve Cloudflare */
    if (!url.pathname.startsWith('/api/')) {
      return env.ASSETS.fetch(request);
    }

    /* el almacén, con la misma forma que el de Netlify y el local */
    const store = {
      async get(clave, opciones) {
        const txt = await env.ESTADO.get(clave);
        if (!txt) return null;
        if (opciones && opciones.type === 'json') {
          try { return JSON.parse(txt); } catch (e) { return null; }
        }
        return txt;
      },
      async setJSON(clave, valor) {
        await env.ESTADO.put(clave, JSON.stringify(valor));
      }
    };

    const manejar = nucleo.crearManejador({
      store: store,
      pinGerencia: env.GERENCIA_PIN
    });

    let cuerpo = null;
    const m = String(request.method).toUpperCase();
    if (m === 'POST' || m === 'PUT') {
      try { cuerpo = await request.text(); } catch (e) { cuerpo = null; }
    }

    let salida;
    try {
      salida = await manejar({ metodo: m, ruta: url.pathname, cuerpo: cuerpo });
    } catch (e) {
      return json(500, { ok: false, error: 'Fallo interno: ' + e.message });
    }

    /* Si la Jefa acaba de publicar y hay un token de GitHub configurado,
       se avisa al Action que regenera Excel/PDF y despliega. No es obligatorio:
       sin el secreto, la publicación queda guardada y se puede lanzar a mano
       con .tools/publicar-turnos.py. */
    if (m === 'POST' && url.pathname === '/api/turnos/publicar' && salida.status === 200 &&
        env.GITHUB_DISPATCH_TOKEN) {
      const repo = env.GITHUB_REPO || 'jonbus/Malatogestion';
      const aviso = fetch(`https://api.github.com/repos/${repo}/dispatches`, {
        method: 'POST',
        headers: {
          'Authorization': 'Bearer ' + env.GITHUB_DISPATCH_TOKEN,
          'Accept': 'application/vnd.github+json',
          'Content-Type': 'application/json',
          'User-Agent': 'malato-app'
        },
        body: JSON.stringify({
          event_type: 'publicar-turnos',
          client_payload: { version: salida.body && salida.body.publicado ? salida.body.publicado.version : 0 }
        })
      }).catch(() => null);
      if (ctx && typeof ctx.waitUntil === 'function') ctx.waitUntil(aviso);
      else await aviso;
    }

    return json(salida.status, Object.assign({ version_funcion: 'cf-1' }, salida.body));
  }
};
