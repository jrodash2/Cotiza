document.querySelectorAll('table[data-paginar]').forEach(tabla => {
  const filas = [...tabla.querySelectorAll('[data-fila]')];
  if (filas.length <= 10) return;
  const grupos = [...tabla.querySelectorAll('.grupo')];
  const pie = document.createElement('div');
  pie.className = 'tes-paginas';
  pie.innerHTML = '<span aria-live="polite"></span><select aria-label="Filas por página"></select><nav aria-label="Páginas del informe"></nav>';
  tabla.after(pie);
  const selector = pie.querySelector('select');
  for (const n of [10, 20, 50, 100]) selector.add(new Option(n + ' filas', n));
  selector.add(new Option('Todas', filas.length));
  const nav = pie.querySelector('nav');
  function mostrar(pagina, desplazar = false) {
    const limite = Number(selector.value);
    const inicio = (pagina - 1) * limite;
    const total = Math.ceil(filas.length / limite);
    filas.forEach((fila, i) => { fila.hidden = i < inicio || i >= inicio + limite; });
    grupos.forEach(grupo => {
      grupo.hidden = !grupo.parentElement.querySelector('[data-fila]:not([hidden])');
    });
    pie.firstChild.textContent = (inicio + 1) + '–' + Math.min(inicio + limite, filas.length) + ' de ' + filas.length;
    nav.replaceChildren();
    function boton(texto, destino, etiqueta) {
      const elemento = document.createElement(destino === pagina ? 'strong' : 'button');
      elemento.textContent = texto;
      if (destino === pagina) elemento.setAttribute('aria-current', 'page');
      else elemento.onclick = () => mostrar(destino, true);
      if (etiqueta) elemento.setAttribute('aria-label', etiqueta);
      nav.append(elemento);
    }
    if (pagina > 1) boton('←', pagina - 1, 'Anterior');
    for (let i = 1; i <= total; i++) {
      if (i === 1 || i === total || Math.abs(i - pagina) <= 1) boton(i, i);
      else if (Math.abs(i - pagina) === 2) nav.append('…');
    }
    if (pagina < total) boton('→', pagina + 1, 'Siguiente');
    if (desplazar) tabla.scrollIntoView({block: 'start'});
  }
  selector.onchange = () => mostrar(1, true);
  mostrar(1);
});
