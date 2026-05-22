function initCarousel(card) {
    const items = card.querySelectorAll('.carousel-item');
    if (items.length <= 1) return;

    let currentIndex = 0;
    const prevBtn = card.querySelector('.carousel-btn.prev');
    const nextBtn = card.querySelector('.carousel-btn.next');

    function showImage(index) {
        items.forEach(item => item.classList.remove('active'));
        items[index].classList.add('active');
    }

    prevBtn.addEventListener('click', (e) => {
        e.preventDefault();
        currentIndex = (currentIndex - 1 + items.length) % items.length;
        showImage(currentIndex);
    });

    nextBtn.addEventListener('click', (e) => {
        e.preventDefault();
        currentIndex = (currentIndex + 1) % items.length;
        showImage(currentIndex);
    });
}

// Initialize carousels on page load
document.querySelectorAll('.restaurant-card').forEach(initCarousel);

// Re-initialize carousels after HTMX swap
document.body.addEventListener('htmx:afterSwap', (event) => {
    const newCard = event.detail.target.querySelector('.restaurant-card') || event.detail.target;
    if (newCard.classList.contains('restaurant-card')) {
        initCarousel(newCard);
    }
});
