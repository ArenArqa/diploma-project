import {esc} from './api.js';

export function imageUrls(car) {
  const images = Array.isArray(car.images) && car.images.length ? car.images : [car.image_url].filter(Boolean);
  return [...new Set(images)];
}
export function galleryMarkup(car, fallback) {
  const images=imageUrls(car), title=`${car.brand.name} ${car.model.name}`;
  return `<section class="vehicle-gallery" data-gallery tabindex="0" role="region" aria-label="${esc(title)} photo gallery">
    <div class="gallery-main car-photo detail-photo"><span class="car-image-fallback">${fallback}</span>${images.length?`<img data-gallery-main src="${esc(images[0])}" alt="${esc(title)} · photo 1" decoding="async">`:''}
      <div class="gallery-navigation"><button type="button" class="gallery-arrow" data-gallery-prev aria-label="Previous photo" ${images.length<2?'disabled':''}>←</button><span class="gallery-counter" data-gallery-count aria-live="polite">${images.length?'1':'0'}/${images.length}</span><button type="button" class="gallery-arrow" data-gallery-next aria-label="Next photo" ${images.length<2?'disabled':''}>→</button></div>
    </div>
    <div class="gallery-thumbnails" aria-label="Choose a photo">${images.map((url,index)=>`<button type="button" class="gallery-thumbnail ${index===0?'selected':''}" data-gallery-index="${index}" aria-label="Show photo ${index+1}" aria-pressed="${index===0}"><img src="${esc(url)}" alt="${esc(title)} · thumbnail ${index+1}" loading="lazy"><span>${index+1}</span></button>`).join('')}</div>
    <p class="muted gallery-stock-note">${car.photo_set_id ? `${images.length} verified view${images.length===1?'':'s'} of the same ${esc(car.color?.toLowerCase() || '')} ${esc(car.body_type || 'vehicle')}. ${images.length===1?'Only one verified view is available.':''} Demo stock photos; listing specifications are synthetic.` : 'Seller-provided photographs.'}</p>
  </section>`;
}
export function wireGallery(container, car) {
  const root=container.querySelector('[data-gallery]');
  if(!root)return;
  const images=imageUrls(car);let index=0, transitionVersion=0;
  function show(next) {
    if(!images.length)return;
    const target=(next+images.length)%images.length;
    if(target===index)return;
    const direction=next>index?1:-1, version=++transitionVersion;
    index=target;
    const main=root.querySelector('[data-gallery-main]');
    root.querySelectorAll('.gallery-outgoing').forEach(image=>image.remove());
    main.getAnimations().forEach(animation=>animation.cancel());
    const frame=main.parentElement;
    const outgoing=main.complete && main.naturalWidth && !main.hidden ? main.cloneNode() : null;
    if(outgoing){outgoing.removeAttribute('data-gallery-main');outgoing.alt='';outgoing.setAttribute('aria-hidden','true');outgoing.className='gallery-outgoing';frame.insertBefore(outgoing,main);}
    main.hidden=false;
    const reveal=()=>{
      if(version!==transitionVersion)return;
      if(!window.matchMedia('(prefers-reduced-motion: reduce)').matches && main.animate){
        const options={duration:260,easing:'cubic-bezier(.22,1,.36,1)'};
        main.animate([{opacity:0,transform:`translateX(${direction*12}px)`},{opacity:1,transform:'translateX(0)'}],options);
        if(outgoing){const animation=outgoing.animate([{opacity:1},{opacity:0}],options);animation.onfinish=()=>outgoing.remove();}
      }else outgoing?.remove();
    };
    main.onload=reveal;
    main.onerror=()=>{if(version===transitionVersion){outgoing?.remove();frame.classList.remove('has-image');}};
    if(!outgoing)frame.classList.remove('has-image');
    main.src=images[index];
    main.alt=`${car.brand.name} ${car.model.name} · photo ${index+1}`;
    root.querySelector('[data-gallery-count]').textContent=`${index+1}/${images.length}`;
    root.querySelectorAll('[data-gallery-index]').forEach((button,i)=>{
      button.classList.toggle('selected',i===index);button.setAttribute('aria-pressed',String(i===index));
    });
  }
  root.addEventListener('click',event=>{
    if(event.target.closest('[data-gallery-prev]'))show(index-1);
    if(event.target.closest('[data-gallery-next]'))show(index+1);
    const thumb=event.target.closest('[data-gallery-index]');if(thumb)show(Number(thumb.dataset.galleryIndex));
  });
  root.addEventListener('keydown',event=>{
    if(event.key==='ArrowLeft'||event.key==='ArrowRight'){event.preventDefault();show(index+(event.key==='ArrowRight'?1:-1));}
  });
  root.querySelectorAll('.gallery-thumbnail img').forEach(img=>img.addEventListener('error',()=>img.hidden=true));
}
