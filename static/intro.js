(function(){
  const screen=document.getElementById('introScreen');
  if(!screen)return;
  const enter=document.getElementById('introEnter');
  const skip=document.getElementById('introSkip');
  let timer;
  function closeIntro(){
    if(!screen.classList.contains('is-visible'))return;
    window.clearTimeout(timer);
    screen.classList.add('is-leaving');
    screen.setAttribute('aria-hidden','true');
    window.setTimeout(()=>{screen.classList.remove('is-visible','is-leaving');screen.style.display='none'},480);
  }
  // Show on every fresh page load, including refreshes and returning visits.
  screen.classList.add('is-visible');
  screen.setAttribute('aria-hidden','false');
  timer=window.setTimeout(closeIntro,6500);
  enter&&enter.addEventListener('click',closeIntro);
  skip&&skip.addEventListener('click',closeIntro);
  document.addEventListener('keydown',e=>{if(e.key==='Escape')closeIntro()});
})();
