(() => {
  const campo = id => document.getElementById('id_' + id);
  const sugerencias = {
    I: ['Diezmos', 'Ofrenda especial', 'Ofrendas de cultos', 'Ofrendas extraordinarias', 'Ingresos extraordinarios', 'Ofrendas de proyectos', 'Venta de garrafones'],
    E: ['Viáticos', 'Servicios', 'Ayuda social', 'Mantenimiento', 'Misiones', 'Compra de garrafones'],
    D: ['Garrafones donados'], A: ['Saldo inicial']
  };
  function indicarConcepto() {
    campo('detalle').placeholder = /^diezmos?$/i.test(campo('categoria').value.trim())
      ? 'Mes o meses, por ejemplo enero y febrero' : 'Detalle para el comprobante';
  }
  campo('categoria').addEventListener('input', indicarConcepto);
  indicarConcepto();
  function calcular() {
    const cantidad = campo('cantidad').valueAsNumber || 0;
    const precio = campo('precio').valueAsNumber || 0;
    document.getElementById('importe').value = campo('tipo').value === 'D'
      ? cantidad + ' garrafones'
      : 'Total Q ' + (cantidad * precio).toLocaleString('es-GT', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  }
  function actualizar() {
    const tipo = campo('tipo').value;
    const lista = sugerencias[tipo] || [];
    document.getElementById('categorias').replaceChildren(...lista.map(s => new Option(s, s)));
    const donacion = tipo === 'D';
    const apertura = tipo === 'A';
    campo('medio').parentElement.hidden = donacion || apertura;
    campo('precio').readOnly = donacion;
    campo('cantidad').readOnly = apertura;
    if (donacion) {
      campo('precio').value = 0;
      window.jQuery(campo('fondo')).val('P').trigger('change');
    }
    if (apertura) campo('cantidad').value = 1;
    if (donacion || apertura) campo('categoria').value = lista[0];
    else if (['Saldo inicial', 'Garrafones donados'].includes(campo('categoria').value)) campo('categoria').value = '';
    document.getElementById('ayuda').textContent = donacion ? 'Solo se contabilizan unidades, sin afectar el saldo.'
      : apertura ? 'Registra una sola vez el saldo con el que comienza este fondo.'
      : 'Para un importe único deja la cantidad en 1. Puedes escribir una categoría nueva.';
    calcular();
  }
  window.jQuery(campo('tipo')).on('change', actualizar);
  campo('precio').addEventListener('input', calcular);
  campo('cantidad').addEventListener('input', calcular);
  actualizar();
})();
