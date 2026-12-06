document.querySelectorAll('form').forEach(f=>f.addEventListener('submit',()=>{if(f.checkValidity()){const b=f.querySelector('button');if(b){b.disabled=true;b.textContent='Please wait…'}}}));
