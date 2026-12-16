
// ==========================
// TYPING ANIMATION
// ==========================

const typingElement = document.getElementById("typing");

const words = [
    "Networking",
    "Programming",
    "Linux",
    "Cyber Security"
];

let wordIndex = 0;
let charIndex = 0;
let deleting = false;

function typeEffect() {
    if (!typingElement) return;

    const currentWord = words[wordIndex];

    charIndex += deleting ? -1 : 1;

    typingElement.textContent =
        currentWord.substring(0, charIndex);

    let speed = deleting ? 60 : 110;

    if (!deleting && charIndex === currentWord.length) {
        deleting = true;
        speed = 1200;
    } else if (deleting && charIndex === 0) {
        deleting = false;
        wordIndex = (wordIndex + 1) % words.length;
    }

    setTimeout(typeEffect, speed);
}

if (typingElement) {
    typeEffect();
}


// ==========================
// SCROLL REVEAL
// ==========================

const revealElements = document.querySelectorAll(".reveal");

if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add("active");
                observer.unobserve(entry.target);
            }
        });
    }, {
        threshold: 0.12
    });

    revealElements.forEach((element) => {
        observer.observe(element);
    });
} else {
    revealElements.forEach((element) => {
        element.classList.add("active");
    });
}


// ==========================
// DARK / LIGHT MODE
// ==========================

const themeButton = document.getElementById("theme-toggle");

function updateTheme(isLight) {
    document.body.classList.toggle("light-mode", isLight);

    if (themeButton) {
        themeButton.textContent =
            isLight ? "Dark Mode" : "Light Mode";
    }
}

let savedTheme = null;

try {
    savedTheme = localStorage.getItem("portfolio-theme");
} catch (error) {
    console.warn("Theme storage tidak tersedia.");
}

updateTheme(savedTheme === "light");

if (themeButton) {
    themeButton.addEventListener("click", () => {
        const isLight =
            !document.body.classList.contains("light-mode");

        updateTheme(isLight);

        try {
            localStorage.setItem(
                "portfolio-theme",
                isLight ? "light" : "dark"
            );
        } catch (error) {
            console.warn("Tema tidak dapat disimpan.");
        }
    });
}


// ==========================
// MOBILE NAVIGATION
// ==========================

const menuButton = document.getElementById("menu-toggle");
const navigation = document.getElementById("primary-nav");

if (menuButton && navigation) {
    menuButton.addEventListener("click", () => {
        const isOpen = navigation.classList.toggle("open");

        menuButton.setAttribute("aria-expanded", isOpen);
        menuButton.textContent = isOpen ? "Close" : "Menu";
    });

    navigation.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", () => {
            navigation.classList.remove("open");

            menuButton.setAttribute("aria-expanded", "false");
            menuButton.textContent = "Menu";
        });
    });
}


// ==========================
// FOOTER YEAR
// ==========================

const yearElement = document.getElementById("year");

if (yearElement) {
    yearElement.textContent = new Date().getFullYear();
}

console.log("Portfolio Dafa berhasil dimuat!");
