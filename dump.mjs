import fs from 'node:fs'; import vm from 'node:vm';
const data = fs.readFileSync('js/data.js','utf8');
const ctx = vm.createContext({});
vm.runInContext(data + '\nglobalThis.EX = EXERCISES;', ctx);
fs.writeFileSync('unsloth-tmp/exercises.json', JSON.stringify(ctx.EX, null, 1));
console.log('exercises:', ctx.EX.length, ctx.EX.map(e=>e.id).join(', '));
