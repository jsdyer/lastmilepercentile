// The V2 homepage embeds this same-origin panel on request. It receives only
// the panel height. Readings stay here unless the reader opens a comparison.
const reportHeight = () => {
  if (parent !== window) parent.postMessage({
    type:'coolcode-speed-height',
    height:Math.ceil(document.body.getBoundingClientRect().height)
  }, location.origin);
};
new ResizeObserver(reportHeight).observe(document.body);
reportHeight();
