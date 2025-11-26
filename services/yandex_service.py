import React, { useState, useEffect } from "react";
import axios from "axios";

const FLASK_API = `http://${window.location.hostname}:5001`;

export default function YandexMarketPage() {
  const [orders, setOrders] = useState([]);
  const [filteredOrders, setFilteredOrders] = useState([]);
  const [selectedOrders, setSelectedOrders] = useState([]);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState("");
  const [dateFilter, setDateFilter] = useState("today");
  const [debugInfo, setDebugInfo] = useState("");

  // Загрузка заказов
  const fetchOrders = async () => {
    setLoading(true);
    setStatus("🔄 Загружаем заказы Яндекс Маркет...");
    setDebugInfo("");
    
    try {
      const response = await axios.get(`${FLASK_API}/api/yandex/orders`);
      console.log("📡 Полный ответ от API:", response.data);
      
      if (response.data.status === "success") {
        const ordersData = response.data.orders || [];
        setOrders(ordersData);
        
        // Отладочная информация
        setDebugInfo(`
✅ API ответил успешно
📦 Заказов получено: ${ordersData.length}
🔍 Первый заказ: ${ordersData[0] ? JSON.stringify(ordersData[0], null, 2) : 'нет'}
        `);
        
        setStatus(`✅ ${response.data.message || `Загружено ${ordersData.length} заказов`}`);
      } else {
        setStatus(`❌ ${response.data.error || "Неизвестная ошибка"}`);
      }
    } catch (error) {
      console.error("❌ Ошибка загрузки заказов:", error);
      setStatus(`❌ Ошибка загрузки заказов: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  // Диагностика API
  const debugApi = async () => {
    setLoading(true);
    setStatus("🔧 Диагностика API...");
    
    try {
      const response = await axios.get(`${FLASK_API}/api/yandex/debug`);
      console.log("🔧 Диагностика:", response.data);
      setStatus(`🔧 Диагностика: Статус ${response.data.api_status}, Ответ: ${response.data.response_preview}`);
    } catch (error) {
      console.error("❌ Ошибка диагностики:", error);
      setStatus(`❌ Ошибка диагностики: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOrders();
  }, []);

  // Фильтрация заказов по дате - ИСПРАВЛЕННАЯ ВЕРСИЯ
  useEffect(() => {
    console.log("🔄 Фильтрация заказов...", orders.length);
    
    if (!orders.length) {
      setFilteredOrders([]);
      return;
    }

    const today = new Date();
    const tomorrow = new Date(today);
    tomorrow.setDate(tomorrow.getDate() + 1);

    // Нормализуем даты для сравнения
    const todayStr = today.toISOString().split('T')[0];
    const tomorrowStr = tomorrow.toISOString().split('T')[0];

    const filtered = orders.filter(order => {
      if (!order.ship_date) {
        console.log("❌ Заказ без даты:", order);
        return false;
      }
      
      // Преобразуем ship_date в строку для сравнения
      const shipDateStr = order.ship_date.split('T')[0];
      console.log(`📅 Сравниваем: ${shipDateStr} с ${todayStr}/${tomorrowStr}`);
      
      switch (dateFilter) {
        case "today":
          return shipDateStr === todayStr;
        case "tomorrow":
          return shipDateStr === tomorrowStr;
        case "both":
          return shipDateStr === todayStr || shipDateStr === tomorrowStr;
        case "all":
          return true;
        default:
          return true;
      }
    });

    console.log(`✅ Отфильтровано: ${filtered.length} заказов`);
    setFilteredOrders(filtered);
  }, [orders, dateFilter]);

  // Выбор/снятие выбора заказа
  const toggleOrderSelection = (orderId) => {
    setSelectedOrders(prev => 
      prev.includes(orderId) 
        ? prev.filter(id => id !== orderId)
        : [...prev, orderId]
    );
  };

  // Выбор всех заказов
  const selectAllOrders = () => {
    setSelectedOrders(filteredOrders.map(order => order.id));
  };

  // Снятие выбора со всех заказов
  const deselectAllOrders = () => {
    setSelectedOrders([]);
  };

  // Экспорт выбранных заказов
  const exportSelectedOrders = async () => {
    if (selectedOrders.length === 0) {
      setStatus("❌ Не выбрано ни одного заказа");
      return;
    }

    setLoading(true);
    setStatus("📤 Экспортируем выбранные заказы...");

    try {
      const selectedOrdersData = filteredOrders.filter(order => 
        selectedOrders.includes(order.id)
      );

      const response = await axios.post(`${FLASK_API}/api/yandex/export`, {
        orders: selectedOrdersData
      });

      console.log("📤 Ответ экспорта:", response.data);

      if (response.data.status === "success") {
        setStatus(`✅ ${response.data.message}`);
        
        if (response.data.file_path) {
          setStatus(prev => prev + `\n📁 Файл: ${response.data.file_path}`);
        }
        
        if (response.data.exe_status) {
          setStatus(prev => prev + `\n🔧 ${response.data.exe_status}`);
        }
      } else {
        setStatus(`❌ ${response.data.message || "Ошибка при экспорте"}`);
      }
    } catch (error) {
      console.error("❌ Ошибка экспорта:", error);
      setStatus(`❌ Ошибка при экспорте заказов: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  // Форматирование даты
  const formatDate = (dateString) => {
    if (!dateString) return "Не указана";
    try {
      const date = new Date(dateString);
      return date.toLocaleDateString('ru-RU');
    } catch (e) {
      return "Ошибка даты";
    }
  };

  // Получить выбранные заказы для отображения
  const getSelectedOrdersCount = () => {
    return selectedOrders.length;
  };

  return (
    <div style={{ 
      padding: 20, 
      color: "#fff", 
      background: "#1f1f2e", 
      minHeight: "100vh",
      fontFamily: "'Segoe UI', Tahoma, sans-serif"
    }}>
      {/* Заголовок и управление */}
      <div style={{ 
        display: "flex", 
        justifyContent: "space-between", 
        alignItems: "center", 
        marginBottom: 30,
        flexWrap: "wrap",
        gap: 15
      }}>
        <div>
          <h1 style={{ 
            margin: 0, 
            background: "linear-gradient(45deg, #ff3333, #ff6666)",
            WebkitBackgroundClip: "text",
            WebkitTextFillColor: "transparent",
            display: "inline-block"
          }}>
            🛍️ Яндекс Маркет FBS
          </h1>
          <div style={{ color: "#ccc", fontSize: 14, marginTop: 5 }}>
            Управление заказами FBS
          </div>
        </div>
        
        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          <button
            onClick={debugApi}
            disabled={loading}
            style={{
              padding: "10px 20px",
              background: "#666",
              color: "#fff",
              border: "none",
              borderRadius: 8,
              cursor: loading ? "not-allowed" : "pointer",
              fontWeight: 600
            }}
          >
            🔧 Диагностика
          </button>

          <button
            onClick={fetchOrders}
            disabled={loading}
            style={{
              padding: "10px 20px",
              background: loading ? "#666" : "#965de9",
              color: "#fff",
              border: "none",
              borderRadius: 8,
              cursor: loading ? "not-allowed" : "pointer",
              fontWeight: 600,
              transition: "all 0.3s ease",
              opacity: loading ? 0.7 : 1
            }}
            onMouseEnter={(e) => !loading && (e.target.style.background = "#b66bff")}
            onMouseLeave={(e) => !loading && (e.target.style.background = "#965de9")}
          >
            {loading ? "⏳" : "🔄"} Обновить
          </button>

          <select
            value={dateFilter}
            onChange={(e) => setDateFilter(e.target.value)}
            style={{
              padding: "10px 15px",
              background: "#2a2a3d",
              color: "#fff",
              border: "1px solid #555",
              borderRadius: 8,
              cursor: "pointer"
            }}
          >
            <option value="today">Сегодня</option>
            <option value="tomorrow">Завтра</option>
            <option value="both">Сегодня и завтра</option>
            <option value="all">Все даты</option>
          </select>
        </div>
      </div>

      {/* Статус */}
      {status && (
        <div style={{ 
          background: "#2a2a3d", 
          padding: 15, 
          borderRadius: 10, 
          marginBottom: 20,
          border: "1px solid #444",
          whiteSpace: "pre-wrap",
          fontSize: 14
        }}>
          {status}
        </div>
      )}

      {/* Отладочная информация */}
      {debugInfo && (
        <div style={{ 
          background: "#2a2a1a", 
          padding: 15, 
          borderRadius: 10, 
          marginBottom: 20,
          border: "1px solid #555",
          whiteSpace: "pre-wrap",
          fontSize: 12,
          color: "#ccc",
          fontFamily: "monospace"
        }}>
          🔧 Отладочная информация:
          {debugInfo}
        </div>
      )}

      {/* Статистика */}
      <div style={{ 
        display: "grid", 
        gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", 
        gap: 15, 
        marginBottom: 25 
      }}>
        <MetricCard 
          title="Всего заказов" 
          value={orders.length} 
          color="#ff3333"
          icon="📦"
        />
        <MetricCard 
          title="Отфильтровано" 
          value={filteredOrders.length} 
          color="#ff9966"
          icon="🔍"
        />
        <MetricCard 
          title="Выбрано" 
          value={getSelectedOrdersCount()} 
          color="#66ff66"
          icon="✅"
        />
        <MetricCard 
          title="Готово к экспорту" 
          value={getSelectedOrdersCount()} 
          color="#6699ff"
          icon="📤"
        />
      </div>

      {/* Управление выбором */}
      {filteredOrders.length > 0 && (
        <div style={{ 
          display: "flex", 
          gap: 10, 
          marginBottom: 20,
          flexWrap: "wrap"
        }}>
          <button
            onClick={selectAllOrders}
            style={{
              padding: "8px 16px",
              background: "#2a2a3d",
              color: "#fff",
              border: "1px solid #555",
              borderRadius: 6,
              cursor: "pointer",
              fontSize: 14
            }}
          >
            ✅ Выбрать все
          </button>
          <button
            onClick={deselectAllOrders}
            style={{
              padding: "8px 16px",
              background: "#2a2a3d",
              color: "#fff",
              border: "1px solid #555",
              borderRadius: 6,
              cursor: "pointer",
              fontSize: 14
            }}
          >
            ❌ Снять выбор
          </button>
          <button
            onClick={exportSelectedOrders}
            disabled={selectedOrders.length === 0 || loading}
            style={{
              padding: "8px 16px",
              background: selectedOrders.length === 0 ? "#666" : "#ff3333",
              color: "#fff",
              border: "none",
              borderRadius: 6,
              cursor: selectedOrders.length === 0 ? "not-allowed" : "pointer",
              fontWeight: 600,
              marginLeft: "auto"
            }}
          >
            🚀 Экспорт выбранных ({getSelectedOrdersCount()})
          </button>
        </div>
      )}

      {/* Список заказов */}
      <div style={{ 
        background: "#2a2a3d", 
        borderRadius: 10, 
        overflow: "hidden",
        border: "1px solid #444"
      }}>
        {filteredOrders.length === 0 ? (
          <div style={{ 
            padding: 40, 
            textAlign: "center", 
            color: "#ccc",
            fontSize: 16
          }}>
            {loading ? "Загрузка..." : orders.length > 0 ? 
              "Нет заказов для выбранной даты. Попробуйте изменить фильтр." : 
              "Нет заказов для отображения"}
          </div>
        ) : (
          <div style={{ maxHeight: "60vh", overflowY: "auto" }}>
            {filteredOrders.map((order, index) => (
              <OrderCard
                key={order.id}
                order={order}
                index={index}
                isSelected={selectedOrders.includes(order.id)}
                onToggle={() => toggleOrderSelection(order.id)}
                formatDate={formatDate}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

// Компонент карточки заказа
function OrderCard({ order, index, isSelected, onToggle, formatDate }) {
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        padding: "15px 20px",
        background: index % 2 === 0 ? "#2a2a3d" : "#24243a",
        borderBottom: "1px solid #444",
        transition: "all 0.2s ease",
        cursor: "pointer"
      }}
      onMouseEnter={(e) => {
        e.currentTarget.style.background = "#3c3055";
      }}
      onMouseLeave={(e) => {
        e.currentTarget.style.background = index % 2 === 0 ? "#2a2a3d" : "#24243a";
      }}
      onClick={onToggle}
    >
      {/* Чекбокс */}
      <div style={{ marginRight: 15 }}>
        <div
          style={{
            width: 20,
            height: 20,
            border: `2px solid ${isSelected ? "#ff3333" : "#666"}`,
            borderRadius: 4,
            background: isSelected ? "#ff3333" : "transparent",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            transition: "all 0.2s ease"
          }}
        >
          {isSelected && "✓"}
        </div>
      </div>

      {/* Информация о заказе */}
      <div style={{ flex: 1 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
          <div>
            <div style={{ fontWeight: "bold", fontSize: 16, marginBottom: 5 }}>
              Заказ #{order.id}
            </div>
            <div style={{ color: "#ccc", fontSize: 14, marginBottom: 3 }}>
              Артикул: <span style={{ color: "#fff" }}>{order.offer}</span>
            </div>
            <div style={{ color: "#ccc", fontSize: 12 }}>
              Товар: <span style={{ color: "#fff" }}>{order.product_name}</span>
            </div>
            <div style={{ color: "#ccc", fontSize: 12 }}>
              Количество: <span style={{ color: "#fff" }}>{order.quantity} шт</span>
            </div>
          </div>
          
          <div style={{ textAlign: "right" }}>
            <div style={{ 
              background: getDateColor(order.ship_date),
              padding: "4px 8px",
              borderRadius: 12,
              fontSize: 12,
              fontWeight: "bold",
              marginBottom: 5
            }}>
              📅 {formatDate(order.ship_date)}
            </div>
            <div style={{ 
              color: "#ccc", 
              fontSize: 11,
              background: "#3a3a4d",
              padding: "2px 6px",
              borderRadius: 8
            }}>
              {order.status}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

// Компонент метрики
function MetricCard({ title, value, color, icon }) {
  return (
    <div style={{
      background: "#2a2a3d",
      padding: "20px",
      borderRadius: "10px",
      textAlign: "center",
      borderLeft: `4px solid ${color}`,
      transition: "transform 0.2s ease"
    }}
    onMouseEnter={(e) => e.currentTarget.style.transform = "translateY(-2px)"}
    onMouseLeave={(e) => e.currentTarget.style.transform = "translateY(0)"}
    >
      <div style={{ fontSize: "24px", marginBottom: "10px" }}>{icon}</div>
      <div style={{ fontSize: "12px", color: "#ccc", marginBottom: "8px" }}>{title}</div>
      <div style={{ fontSize: "24px", fontWeight: "bold", color: color }}>{value}</div>
    </div>
  );
}

// Функция для определения цвета даты
function getDateColor(dateString) {
  if (!dateString) return "#666";
  
  try {
    const today = new Date();
    const tomorrow = new Date(today);
    tomorrow.setDate(tomorrow.getDate() + 1);
    
    const shipDate = new Date(dateString);
    
    if (shipDate.toDateString() === today.toDateString()) {
      return "#ff3333";
    } else if (shipDate.toDateString() === tomorrow.toDateString()) {
      return "#ff9966";
    } else {
      return "#666";
    }
  } catch (e) {
    return "#666";
  }
}