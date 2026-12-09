document.addEventListener('DOMContentLoaded',function(){
  var h=document.getElementById('hamburger'),m=document.getElementById('mobileMenu');
  if(h&&m)h.addEventListener('click',function(){m.classList.toggle('open');});
});
