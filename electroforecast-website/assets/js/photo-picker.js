/* Two-button photo picker: "Choose File" or "Take Picture".
   Both fill the same named <input type="file">, so the form submits one field.
   Markup: see nameplate fields in my-appliances.html / my-submissions.html. */
(function () {
  function parts(prefix) {
    return {
      input: document.getElementById(`${prefix}-nameplate`),
      camera: document.getElementById(`${prefix}-nameplate-camera`),
      preview: document.getElementById(`${prefix}-nameplate-preview`),
    };
  }

  function clear(prefix) {
    const { input, camera, preview } = parts(prefix);
    if (!input) return;
    input.value = '';
    if (camera) camera.value = '';
    const img = preview.querySelector('img');
    if (img.src.startsWith('blob:')) URL.revokeObjectURL(img.src);
    img.removeAttribute('src');
    preview.hidden = true;
  }

  function show(prefix, file) {
    const { preview } = parts(prefix);
    const img = preview.querySelector('img');
    if (img.src.startsWith('blob:')) URL.revokeObjectURL(img.src);
    img.src = URL.createObjectURL(file);
    preview.querySelector('span').textContent = file.name || 'Photo';
    preview.hidden = false;
  }

  function init(prefix) {
    const { input, camera, preview } = parts(prefix);
    if (!input) return;
    const field = input.closest('.nameplate-field');
    field.querySelectorAll('[data-photo-pick]').forEach(button => {
      button.addEventListener('click', () => {
        (button.dataset.photoPick === 'camera' ? camera : input).click();
      });
    });
    input.addEventListener('change', () => {
      if (input.files[0]) show(prefix, input.files[0]); else clear(prefix);
    });
    camera.addEventListener('change', () => {
      const file = camera.files[0];
      if (!file) return;
      // Move the camera shot into the named input so it is what gets submitted.
      const transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      camera.value = '';
      show(prefix, file);
    });
    preview.querySelector('[data-photo-remove]').addEventListener('click', () => clear(prefix));
    input.form.addEventListener('reset', () => clear(prefix));
  }

  window.ElectroPhotoPicker = { init, clear };
})();
