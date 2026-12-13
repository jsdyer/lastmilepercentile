// Decimal gigabytes. Keep the rate in the fragment, never in the request URL.
export function plan(mbps, direction) {
  if (!['download', 'upload'].includes(direction) || !Number.isFinite(mbps)
      || mbps < .0001 || mbps > 100000) return null;
  const rate = Number(mbps.toFixed(6));
  const seconds = 8000 / rate;
  const rounded = Math.round(seconds);
  const parts = [
    [Math.floor(rounded / 86400), 'd'], [Math.floor(rounded / 3600) % 24, 'h'],
    [Math.floor(rounded / 60) % 60, 'min'], [rounded % 60, 's'],
  ];
  const time = seconds < 9.995 ? Number(seconds.toFixed(2)) + ' s'
    : parts.filter(([n]) => n).map(pair => pair.join(' ')).join(' ');
  return {rate, time, fragment: '#' + direction + '-mbps=' + rate};
}
