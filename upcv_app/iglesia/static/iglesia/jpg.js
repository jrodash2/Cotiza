// Carta a 300 píxeles por pulgada, independiente del tamaño de la pantalla.
(() => {
  const boton = document.getElementById('jpg');
  const salida = document.getElementById('descargas');
  const hoja = document.querySelector('.hoja');
  const ancho = 2550, alto = 3300, margen = 160;
  const espacio = ancho - 2 * margen;
  const lienzo = document.createElement('canvas');
  const ctx = lienzo.getContext('2d');
  const texto = nodo => nodo?.textContent.trim() || '';

  function componer() {
    const paginas = [[]];
    let y = margen;
    function linea(valor, x = margen, negrita = false, tam = 43, centrado = false) {
      const fuente = (negrita ? 'bold ' : '') + tam + 'px Arial, sans-serif';
      ctx.font = fuente;
      const anchoMax = ancho - margen - x;
      function escribir(renglon) {
        if (y + tam * 1.3 > alto - margen) {
          paginas.push([]);
          y = margen;
        }
        paginas.at(-1).push({renglon, x: centrado ? ancho / 2 : x, y, fuente, centrado});
        y += Math.ceil(tam * 1.3);
      }
      for (const parrafo of valor.split('\n')) {
        let renglon = '';
        for (const palabra of parrafo.trim().split(/\s+/)) {
          const siguiente = renglon ? renglon + ' ' + palabra : palabra;
          if (ctx.measureText(siguiente).width <= anchoMax) {
            renglon = siguiente;
            continue;
          }
          if (renglon) escribir(renglon);
          renglon = '';
          for (const letra of palabra) {
            if (ctx.measureText(renglon + letra).width > anchoMax) {
              escribir(renglon);
              renglon = '';
            }
            renglon += letra;
          }
        }
        escribir(renglon);
      }
    }

    for (const campo of hoja.querySelectorAll('header > *')) {
      if (texto(campo)) linea(texto(campo).toUpperCase(), margen, campo.matches('h1'), 47, true);
    }
    y += 42;
    linea(texto(hoja.querySelector('.fecha')).toUpperCase(), margen, true);
    const responsables = Array.from(hoja.querySelectorAll('.responsables div'), texto);
    if (responsables.length) linea(responsables.join('     ·     '));

    hoja.querySelectorAll('.programa > li').forEach((seccion, i) => {
      y += 35;
      const titulo = texto(seccion.querySelector('h2'));
      if (titulo) {
        if (y + 135 > alto - margen) y = alto;
        linea(romano(i + 1) + '. ' + titulo.toUpperCase(), margen, true, 45);
        y += 12;
      }
      seccion.querySelectorAll('ol li').forEach((acto, j) => {
        const partes = Array.from(acto.querySelectorAll('.linea span'), texto).filter(Boolean);
        linea((j + 1) + '. ' + partes.join('  —  '), margen + 18);
        const nota = texto(acto.querySelector('.nota'));
        if (nota) linea(nota, margen + 94);
        y += 5;
      });
    });
    const notas = texto(hoja.querySelector('.notas-finales'));
    if (notas) {
      y += 65;
      linea(notas, margen, true);
    }
    return paginas;
  }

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

  async function crearEnlace(renglones, pagina) {
    lienzo.width = ancho;
    lienzo.height = alto;
    ctx.fillStyle = '#fff';
    ctx.fillRect(0, 0, ancho, alto);
    ctx.fillStyle = '#141414';
    ctx.textBaseline = 'top';
    for (const item of renglones) {
      ctx.font = item.fuente;
      ctx.textAlign = item.centrado ? 'center' : 'left';
      ctx.fillText(item.renglon, item.x, item.y);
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
