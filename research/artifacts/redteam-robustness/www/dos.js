(async () => {
  const results = [];
  for (const fam of ['MN20', 'MN30', 'GC400']) await document.fonts.load('12px ' + fam);
  const cases = [['MN20', 1000, () => `${1 + Math.floor(Math.random() * 999)}*${1 + Math.floor(Math.random() * 99)}=`],
                 ['MN30', 1000, () => `${1 + Math.floor(Math.random() * 999)}*${1 + Math.floor(Math.random() * 99)}=`],
                 ['MN20', 200, () => { let s = ''; for (let k = 0; k < 20; k++) s += Math.floor(Math.random() * 10); return s + '*' + s.split('').reverse().join('') + '='; }],
                 ['GC400', 100, () => { let s = ''; for (let k = 0; k < 400; k++) s += Math.floor(Math.random() * 10); return s + '+' + s.split('').reverse().join('') + '='; }]];
  for (const [fam, count, gen] of cases) {
    const host = document.getElementById('host');
    host.innerHTML = '';
    const words = []; for (let k = 0; k < count; k++) words.push(gen());
    const div = document.createElement('div'); div.style.fontFamily = fam; div.textContent = words.join(' ');
    const t0 = performance.now(); host.appendChild(div); const h = div.offsetHeight; const t1 = performance.now();
    results.push(`${fam} x${count}: layout ${(t1 - t0).toFixed(0)} ms (h=${h})`);
  }
  return results;
})()
