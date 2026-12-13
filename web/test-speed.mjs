const start = document.querySelector('#test-start');
const status = document.querySelector('#test-state');
const result = document.querySelector('#test-readings');
const testRoot = new URL('./ndt/',import.meta.url);
const links = document.querySelector('#test-links');
const directionField = document.querySelector('#direction');
const speeds = new Map();
const formatted = new Intl.NumberFormat('en-CA',{maximumFractionDigits:4});
const reading = v => v.toFixed(v < 1 ? 4 : 2);

function save(direction,value) {
  if (!Number.isFinite(value) || value <= 0) return;
  value = Number(reading(value));
  speeds.set(direction,value);
  if (!directionField) {
    const link = document.createElement('a');
    link.href = '../#speed=' + encodeURIComponent(reading(value)) + '&direction=' + direction;
    link.textContent = 'Compare ' + direction + ' →';
    links.append(link);
  } else {
    const link = document.createElement('a');
    link.href = '#transfer-plan';
    link.textContent = 'Simulate ' + direction + ' ↓';
    link.addEventListener('click', () => {
      directionField.value = direction;
      directionField.dispatchEvent(new Event('change'));
    });
    links.append(link);
  }
  result.textContent = [...speeds].map(([name,rate]) => name+' '+formatted.format(rate)+' Mbps').join(' · ');
}
function apply() {
  if (!directionField) return;
  const value = speeds.get(directionField.value);
  if (value !== undefined) {
    const field = document.querySelector('#speed');
    field.value = reading(value);
    field.dispatchEvent(new Event('input'));
  }
}
directionField?.addEventListener('change', () => {
  if (speeds.size && !speeds.has(directionField.value)) {
    const field = document.querySelector('#speed');
    field.value = '';
    field.dispatchEvent(new Event('input'));
  } else apply();
});
start.addEventListener('click', async () => {
  if (start.disabled) return;
  start.disabled = true;
  speeds.clear();
  if (directionField) {
    const field = document.querySelector('#speed');
    field.value = '';
    field.dispatchEvent(new Event('input'));
  }
  links.replaceChildren();
  result.textContent = '';
  status.textContent = 'Finding an M-Lab test server…';
  try {
    const code = await window.ndt7.test({
      userAcceptedDataPolicy:true, metadata:{client_name:'coolcode-lastmilepercentile',client_version:'1.0'},
      downloadworkerfile:new URL('ndt7-download-worker.js',testRoot).href,
      uploadworkerfile:new URL('ndt7-upload-worker.js',testRoot).href
    }, {
      downloadStart() { status.textContent = 'Measuring download speed…'; },
      downloadComplete(data) { save('download',data.LastClientMeasurement?.MeanClientMbps); apply(); },
      uploadStart() { status.textContent = 'Measuring upload speed…'; },
      uploadComplete(data) {
        const stats = data.LastServerMeasurement?.TCPInfo;
        if (stats?.ElapsedTime > 0) save('upload',8*stats.BytesReceived/stats.ElapsedTime);
        apply();
      },
      error() { status.textContent = 'An M-Lab test connection could not finish.'; }
    });
    status.textContent = code === 0 && speeds.size === 2
      ? (directionField ? 'Test complete. Choose your city and network to compare the measured speed.'
                        : 'Test complete. Open a comparison below and choose your city and network.')
      : 'The test did not return both speeds. Compare any result shown or enter a speed in the full tool.';
  } catch {
    status.textContent = 'M-Lab is unavailable. You can still compare a speed you already know.';
  } finally { start.disabled = false; }
});
