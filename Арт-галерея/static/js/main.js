document.addEventListener('DOMContentLoaded', () => {
    // 1. Появление карточек (оставляем как было)
    const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry, index) => {
            if (entry.isIntersecting) {
                setTimeout(() => entry.target.classList.add('visible'), index * 100);
            }
        });
    }, { threshold: 0.1 });
    document.querySelectorAll('.art-card').forEach(card => observer.observe(card));

    // 2. БЕЗУПРЕЧНО ПЛАВНЫЙ БАРАБАН
    const track = document.querySelector('.gallery-wrapper');
    if (track) {
        let scrollPos = 0;
        const speed = 0.5; // Уменьши до 0.3 для еще большей плавности

        function animate() {
            // Если мышка НЕ над барабаном
            if (!track.matches(':hover')) {
                scrollPos += speed;
                
                // Если дошли до конца — плавно в начало
                if (scrollPos >= track.scrollWidth - track.offsetWidth) {
                    scrollPos = 0;
                }
                
                track.scrollLeft = scrollPos;
            } else {
                // Если пользователь крутит сам, обновляем позицию, чтобы не было прыжка
                scrollPos = track.scrollLeft;
            }
            requestAnimationFrame(animate);
        }
        requestAnimationFrame(animate);
    }
});