(() => {
  const form = document.querySelector('#editor');
  const bloques = document.querySelector('#bloques');
  const plantilla = id => document.getElementById(id).content.firstElementChild.cloneNode(true);
  let cambios = false;

  function numerar() {
    Array.from(bloques.children).forEach((seccion, i) => {
      seccion.querySelector('.numero').textContent = i + 1;
    });
  }

  function controles(fila, destino, tipo) {
    const grupo = document.createElement('div');
    grupo.className = 'btn-group';
    for (const [icono, verbo] of [['↑', 'Subir'], ['↓', 'Bajar'], ['×', 'Eliminar']]) {
      const boton = document.createElement('button');
      boton.type = 'button';
      boton.className = 'btn btn-sm ' + (icono === '×' ? 'btn-outline-danger' : 'btn-light');
      boton.title = verbo + ' ' + tipo;
      boton.setAttribute('aria-label', boton.title);
      boton.textContent = icono;
      boton.onclick = () => {
        if (icono === '×') {
          if (fila.parentNode === bloques && bloques.children.length === 1) {
            alert('Conserva al menos una sección. Puedes dejar su título vacío.');
            return;
          }
          if (!confirm('¿Eliminar esta ' + tipo + ' y su contenido?')) return;
          fila.remove();
        } else {
          const vecino = icono === '↑' ? fila.previousElementSibling : fila.nextElementSibling;
          if (!vecino) return;
          if (icono === '↑') vecino.before(fila);
          else vecino.after(fila);
          boton.focus();
        }
        cambios = true;
        numerar();
      };
      grupo.append(boton);
    }
    destino.append(grupo);
  }

  function actividad(lista, datos = {}) {
    const fila = plantilla('acto');
    const [nombre, detalle, nota] = fila.querySelectorAll('input, textarea');
    nombre.value = datos.nombre || '';
    detalle.value = datos.detalle || '';
    nota.value = datos.nota || '';
    fila.querySelector('details').open = Boolean(nota.value);
    controles(fila, fila.querySelector('.col-lg-auto'), 'actividad');
    lista.append(fila);
    return nombre;
  }

  function seccion(datos) {
    const bloque = plantilla('seccion');
    const titulo = bloque.querySelector('input');
    const lista = bloque.querySelector('ol');
    const cuerpo = bloque.querySelector('.card-body');
    const plegar = bloque.querySelector('.plegar');
    titulo.value = datos.titulo;
    cuerpo.querySelector('button').onclick = () => {
      cambios = true;
      actividad(lista).focus();
    };
    plegar.onclick = () => {
      cuerpo.hidden = !cuerpo.hidden;
      plegar.textContent = cuerpo.hidden ? 'Mostrar' : 'Contraer';
      plegar.setAttribute('aria-expanded', String(!cuerpo.hidden));
    };
    controles(bloque, bloque.querySelector('.card-header'), 'sección');
    datos.actos.forEach(acto => actividad(lista, acto));
    bloques.append(bloque);
    return titulo;
  }

  JSON.parse(document.getElementById('programa').textContent).forEach(seccion);
  numerar();
  document.getElementById('agregar').onclick = () => {
    cambios = true;
    seccion({titulo: '', actos: [{}]}).focus();
    numerar();
  };
  form.oninput = () => { cambios = true; };
  window.addEventListener('beforeunload', event => {
    if (cambios) event.preventDefault();
  });
  form.onsubmit = () => {
    const programa = Array.from(bloques.children, bloque => ({
      titulo: bloque.querySelector('input').value,
      actos: Array.from(bloque.querySelectorAll('li'), fila => {
        const [nombre, detalle, nota] = fila.querySelectorAll('input, textarea');
        return {nombre: nombre.value, detalle: detalle.value, nota: nota.value};
      })
    }));
    document.getElementById('secciones').value = JSON.stringify(programa);
    cambios = false;
  };
  document.getElementById('guardar').disabled = false;
})();

(() => {
  const lista = document.getElementById('mis-iglesias');
  if (!lista) return;
  const nombre = document.getElementById('id_iglesia');
  const direccion = document.getElementById('id_direccion');
  const normalizar = valor => valor.trim().toLowerCase();
  const iglesias = new Map();
  for (const opcion of lista.options) {
    const clave = normalizar(opcion.value);
    if (!iglesias.has(clave)) iglesias.set(clave, opcion.dataset.direccion);
  }
  let sugerida = '';
  function completar() {
    if (direccion.value && direccion.value !== sugerida) return;
    sugerida = iglesias.get(normalizar(nombre.value)) || '';
    direccion.value = sugerida;
  }
  nombre.addEventListener('input', completar);
  completar();
})();
