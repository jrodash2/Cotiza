// Carta a 300 píxeles por pulgada, independiente del tamaño de la pantalla.
(() => {
  const boton = document.getElementById('jpg');
  const salida = document.getElementById('descargas');
  const hoja = document.querySelector('.hoja');
  function romano(numero) {
    let resultado = '';
    for (const [valor, letra] of [[1000,'M'],[900,'CM'],[500,'D'],[400,'CD'],[100,'C'],
      [90,'XC'],[50,'L'],[40,'XL'],[10,'X'],[9,'IX'],[5,'V'],[4,'IV'],[1,'I']]) {
      while (numero >= valor) {
        resultado += letra;
        numero -= valor;
      }
    }
    return resultado;
  }

  // Coordenadas CSS de una hoja carta a 96 ppp, rasterizadas a 300 ppp.
  const lienzo = document.createElement('canvas');
  const ctx = lienzo.getContext('2d');
  const sello = hoja.querySelector('.sello');
  const fuente = bold => (bold ? 'bold ' : '') + '14.667px Arial, sans-serif';
  const ancho = s => ctx.measureText(s).width;

  function envolver(texto, limite) {
    return texto.split('\n').flatMap(parrafo => {
      const lineas = [];
      let fila = '';
      for (const palabra of parrafo.split(/\s+/)) {
        if (fila && ancho(fila + ' ' + palabra) > limite) {
          lineas.push(fila);
          fila = '';
        }
        if (fila) fila += ' ';
        if (ancho(palabra) <= limite) fila += palabra;
        else for (const caracter of palabra) {
          if (ancho(fila + caracter) > limite) {
            lineas.push(fila);
            fila = '';
          }
          fila += caracter;
        }
      }
      return [...lineas, fila];
    });
  }

  function componer() {
    const paginas = [[]];
    let y = 60;
    function reservar(altura = 20) {
      if (y + altura > 980) {
        paginas.push([]);
        y = 60;
      }
    }
    function escribir(texto, x, hasta = 0) {
      paginas[paginas.length - 1].push({texto, x, y, hasta, font: ctx.font});
    }
    function bloque(texto, x = 60, bold = false, centro = false) {
      ctx.font = fuente(bold);
      for (const fila of envolver(texto, centro ? 576 : 756 - x)) {
        reservar();
        escribir(fila, centro ? 408 - ancho(fila) / 2 : x);
        y += 20;
      }
    }
    hoja.querySelectorAll('header div, header h1').forEach(nodo => {
      if (nodo.innerText) bloque(nodo.innerText.toUpperCase(), 60, nodo.tagName === 'H1', true);
    });
    y = Math.max(y, 120) + 19;
    bloque(hoja.querySelector('.fecha').innerText.toUpperCase());
    const personas = [...hoja.querySelectorAll('.responsables div')];
    const juntos = personas.reduce((s, el) => s + ancho(el.innerText), 0) <= 674;
    personas.forEach((el, i) => {
      const valor = el.innerText;
      if (ancho(valor) > 696 || valor.includes('\n')) {
        bloque(valor);
        return;
      }
      reservar();
      const x = i && juntos ? 756 - ancho(valor) : 60;
      escribir(valor, x);
      const fin = x + ancho(valor);
      escribir('', fin - ancho(el.querySelector('u').innerText), fin);
      if (!juntos || i === personas.length - 1) y += 20;
    });

    hoja.querySelectorAll('.programa > li').forEach((seccion, i) => {
      const titulo = seccion.querySelector('h2').innerText.trim();
      if (titulo) {
        y += 14;
        reservar(47);
        bloque(romano(i + 1) + '. ' + titulo.toUpperCase(), 60, true);
        y += 6;
      }
      seccion.querySelectorAll('.linea').forEach((fila, j) => {
        ctx.font = fuente(false);
        const [nombre, detalle] = fila.children;
        const izquierda = envolver(nombre.innerText, detalle ? 229 : 672);
        const derecha = detalle ? envolver(detalle.innerText, 436) : [];
        const filas = Math.max(izquierda.length, derecha.length);
        if (filas <= 10) reservar(filas * 20);
        for (let k = 0; k < filas; k++) {
          reservar();
          const numero = (j + 1) + '.';
          if (!k) escribir(numero, 79 - ancho(numero));
          if (izquierda[k]) escribir(izquierda[k], 84);
          if (detalle && k === izquierda.length - 1) {
            const inicio = 90 + ancho(izquierda[k]);
            if (inicio < 313) escribir('', inicio, 313);
          }
          if (derecha[k]) escribir(derecha[k], 320);
          y += 20;
        }
        if (fila.nextElementSibling) bloque(fila.nextElementSibling.innerText, 99);
        y += 2;
      });
    });
    const notas = hoja.querySelector('.notas-finales');
    if (notas) {
      y += 20;
      bloque(notas.innerText, 60, true);
    }
    return paginas;
  }

  async function crearEnlace(renglones, pagina) {
    lienzo.width = 2550;
    lienzo.height = 3300;
    ctx.scale(300 / 96, 300 / 96);
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, 816, 1056);
    ctx.strokeStyle = '#ba8b3a';
    ctx.lineWidth = 1.5;
    ctx.strokeRect(20, 20, 776, 1016);
    ctx.lineWidth = 0.6;
    ctx.strokeRect(24, 24, 768, 1008);
    ctx.fillStyle = '#775320';
    ctx.fillRect(60, 990, 696, 0.7);
    ctx.font = '11px Arial, sans-serif';
    ctx.textAlign = 'center';
    hoja.querySelector('.firma').innerText.trim().split('\n').forEach((s, i) =>
      ctx.fillText(s, 408, 1006 + i * 15, 690));
    if (pagina === 1) ctx.drawImage(sello, 60, 60, 48, 59);
    ctx.textAlign = 'left';
    ctx.fillStyle = '#202124';
    for (const {texto, x, y, hasta, font} of renglones) {
      ctx.font = font;
      if (hasta) ctx.fillRect(x, y + 16, hasta - x, 0.8);
      else ctx.fillText(texto, x, y + 15);
    }
    const blob = await new Promise(resolve => lienzo.toBlob(resolve, 'image/jpeg', 0.97));
    if (!blob) throw new Error('JPG');
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'orden-' + boton.dataset.fecha + '-' + boton.dataset.id + '-' + pagina + '.jpg';
    link.textContent = 'Página ' + pagina;
    link.className = 'btn btn-light m-1';
    return link;
  }

  boton.onclick = async () => {
    boton.disabled = true;
    salida.querySelectorAll('a').forEach(link => URL.revokeObjectURL(link.href));
    salida.textContent = 'Preparando imagen…';
    try {
      await sello.decode();
      const paginas = componer();
      if (paginas.length === 1) {
        const link = await crearEnlace(paginas[0], 1);
        link.textContent = 'Volver a descargar JPG';
        salida.replaceChildren(link);
        link.click();
      } else {
        salida.textContent = 'Descargar por página ';
        for (const [i, pagina] of paginas.entries()) {
          salida.append(await crearEnlace(pagina, i + 1));
        }
      }
    } catch {
      salida.textContent = 'No se pudo generar el JPG. Intenta de nuevo o usa Imprimir.';
    } finally {
      lienzo.width = 0;
      boton.disabled = false;
    }
  };
  if (new URLSearchParams(location.search).get('jpg') === '1') boton.click();
})();
