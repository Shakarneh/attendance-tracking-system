/**
 * AttendancePro - Главный JavaScript файл
 * Содержит функции для работы с API, авторизацией и токенами
 */

// ============================================
// КОНФИГУРАЦИЯ
// ============================================

const API_URL = "http://127.0.0.1:8000";

// ============================================
// АВТОРИЗАЦИЯ
// ============================================

/**
 * Логин в систему
 * @param {string} username - Логин пользователя
 * @param {string} password - Пароль пользователя
 * @returns {Promise<Object|null>} Данные пользователя или null при ошибке
 */
async function loginUser(username, password) {
    try {
        console.log(`🔑 Попытка входа: ${username}`);
        
        const res = await fetch(`${API_URL}/api/login`, {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: new URLSearchParams({ username, password })
        });
        
        if (!res.ok) {
            const error = await res.json();
            console.error("❌ Ошибка логина:", error);
            showNotification(error.detail || "Неверный логин или пароль", "error");
            return null;
        }
        
        const data = await res.json();

        // /api/login возвращает ТОЛЬКО access_token и token_type.
        // Сначала сохраняем токен — он нужен для следующего запроса к /api/me.
        localStorage.setItem("token", data.access_token);

        // Имя пользователя и роль берём из /api/me (там есть id, username, role).
        // getMe() внутри использует fetchWithAuth(), который читает токен из
        // localStorage — токен уже сохранён выше, поэтому запрос пройдёт.
        const me = await getMe();
        if (me) {
            localStorage.setItem("user_id", me.id);
            localStorage.setItem("username", me.username);
            localStorage.setItem("role", me.role);
        }

        console.log("✅ Токен сохранен:", data.access_token);
        console.log("👤 Пользователь:", me ? me.username : "—");
        console.log("🎭 Роль:", me ? me.role : "—");

        showNotification(`✅ Добро пожаловать, ${me ? me.username : username}!`, "success");

        return me || data;
    } catch (error) {
        console.error("❌ Ошибка соединения:", error);
        showNotification("❌ Ошибка соединения с сервером", "error");
        return null;
    }
}

// ============================================
// ЗАПРОСЫ С ТОКЕНОМ
// ============================================

/**
 * Выполняет запрос к API с авторизацией
 * @param {string} endpoint - Эндпоинт API (например, "/api/courses")
 * @param {Object} options - Дополнительные опции fetch
 * @returns {Promise<Object>} Ответ сервера
 */
async function fetchWithAuth(endpoint, options = {}) {
    const token = localStorage.getItem("token");
    
    if (!token) {
        console.error("❌ Нет токена. Сначала выполните логин.");
        showNotification("❌ Требуется авторизация", "error");
        return null;
    }
    
    try {
        const res = await fetch(`${API_URL}${endpoint}`, {
            ...options,
            headers: {
                "Authorization": "Bearer " + token,
                "Content-Type": "application/json",
                ...options.headers
            }
        });
        
        if (res.status === 401) {
            console.error("❌ Токен истек или недействителен");
            localStorage.removeItem("token");
            localStorage.removeItem("user_id");
            localStorage.removeItem("username");
            localStorage.removeItem("role");
            showNotification("❌ Сессия истекла. Войдите заново.", "error");
            window.location.href = "/";
            return null;
        }
        
        if (!res.ok) {
            const error = await res.json();
            console.error(`❌ Ошибка ${res.status}:`, error);
            showNotification(error.detail || "Ошибка запроса", "error");
            return null;
        }
        
        return await res.json();
    } catch (error) {
        console.error("❌ Ошибка соединения:", error);
        showNotification("❌ Ошибка соединения с сервером", "error");
        return null;
    }
}

// ============================================
// API ФУНКЦИИ
// ============================================

/**
 * Получить список курсов
 */
async function getCourses() {
    console.log("📚 Загрузка курсов...");
    const data = await fetchWithAuth("/api/courses");
    if (data) {
        console.log("📚 Курсы:", data);
    }
    return data;
}

/**
 * Получить данные текущего пользователя
 */
async function getMe() {
    console.log("👤 Загрузка данных пользователя...");
    const data = await fetchWithAuth("/api/me");
    if (data) {
        console.log("👤 Пользователь:", data);
    }
    return data;
}

/**
 * Получить список групп
 */
async function getGroups() {
    console.log("👥 Загрузка групп...");
    const data = await fetchWithAuth("/api/groups");
    if (data) {
        console.log("👥 Группы:", data);
    }
    return data;
}

/**
 * Получить список студентов
 */
async function getStudents() {
    console.log("🎓 Загрузка студентов...");
    const data = await fetchWithAuth("/api/students");
    if (data) {
        console.log("🎓 Студенты:", data);
    }
    return data;
}

/**
 * Получить список преподавателей
 */
async function getTeachers() {
    console.log("👨‍🏫 Загрузка преподавателей...");
    const data = await fetchWithAuth("/api/teachers");
    if (data) {
        console.log("👨‍🏫 Преподаватели:", data);
    }
    return data;
}

/**
 * Получить расписание
 */
async function getSchedule() {
    console.log("📅 Загрузка расписания...");
    const data = await fetchWithAuth("/api/schedule");
    if (data) {
        console.log("📅 Расписание:", data);
    }
    return data;
}

/**
 * Создать курс
 */
async function createCourse(courseData) {
    console.log("📚 Создание курса...");
    const data = await fetchWithAuth("/api/courses", {
        method: "POST",
        body: JSON.stringify(courseData)
    });
    if (data) {
        console.log("✅ Курс создан:", data);
        showNotification("✅ Курс создан успешно!", "success");
    }
    return data;
}

// ============================================
// УТИЛИТЫ
// ============================================

/**
 * Показать уведомление
 */
function showNotification(message, type = "info") {
    const colors = {
        success: "#10B981",
        error: "#EF4444",
        warning: "#F59E0B",
        info: "#3B82F6"
    };
    
    // Удаляем старые уведомления
    document.querySelectorAll(".custom-notification").forEach(el => el.remove());
    
    const notification = document.createElement("div");
    notification.className = "custom-notification";
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        padding: 16px 24px;
        background: ${colors[type] || colors.info};
        color: white;
        border-radius: 8px;
        font-weight: 500;
        z-index: 9999;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        animation: slideUp 0.3s ease;
        max-width: 400px;
        font-family: 'Inter', sans-serif;
    `;
    notification.textContent = message;
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.style.opacity = "0";
        notification.style.transition = "opacity 0.3s ease";
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

/**
 * Выход из системы
 */
function logout() {
    localStorage.removeItem("token");
    localStorage.removeItem("user_id");
    localStorage.removeItem("username");
    localStorage.removeItem("role");
    showNotification("👋 Выход из системы", "info");
    window.location.href = "/";
}

/**
 * Проверка авторизации
 */
function isAuthenticated() {
    return !!localStorage.getItem("token");
}

/**
 * Получить текущего пользователя из localStorage
 */
function getCurrentUser() {
    return {
        id: localStorage.getItem("user_id"),
        username: localStorage.getItem("username"),
        role: localStorage.getItem("role")
    };
}

// ============================================
// ТЕСТОВЫЙ ЗАПУСК
// ============================================

/**
 * Автоматический запуск при загрузке страницы
 */
document.addEventListener("DOMContentLoaded", async function() {
    console.log("🚀 AttendancePro загружен");
    console.log(`📡 API URL: ${API_URL}`);
    
    // Проверяем, есть ли уже токен
    const token = localStorage.getItem("token");
    
    if (token) {
        console.log("🔑 Токен уже есть:", token);
        
        // Проверяем, валидный ли токен
        const user = await getMe();
        if (user) {
            console.log(`👋 Добро пожаловать, ${user.username}!`);
        } else {
            // Токен невалидный - удаляем
            localStorage.removeItem("token");
            localStorage.removeItem("user_id");
            localStorage.removeItem("username");
            localStorage.removeItem("role");
        }
    } else {
        console.log("🔑 Токена нет. Выполняем автоматический вход...");
        
        // Автоматический вход для демо
        const user = await loginUser("admin", "admin123");
        
        if (user) {
            console.log("✅ Автоматический вход выполнен!");
            
            // Загружаем данные
            await getCourses();
            await getMe();
            
            console.log("📊 Все данные загружены!");
        }
    }
});

// ============================================
// ЭКСПОРТ ДЛЯ ИСПОЛЬЗОВАНИЯ В ДРУГИХ ФАЙЛАХ
// ============================================

window.API_URL = API_URL;
window.loginUser = loginUser;
window.fetchWithAuth = fetchWithAuth;
window.getCourses = getCourses;
window.getMe = getMe;
window.getGroups = getGroups;
window.getStudents = getStudents;
window.getTeachers = getTeachers;
window.getSchedule = getSchedule;
window.createCourse = createCourse;
window.showNotification = showNotification;
window.logout = logout;
window.isAuthenticated = isAuthenticated;
window.getCurrentUser = getCurrentUser;

console.log("✅ Все функции загружены!");
console.log("📖 Используйте: loginUser(), getCourses(), getMe() и др.");