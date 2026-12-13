// static/js/shop.js

document.addEventListener("DOMContentLoaded", function () {
    const searchInput = document.getElementById("searchInput");
    const categoryFilter = document.getElementById("categoryFilter");
    const productContainer = document.getElementById("productContainer");
  
    function fetchFilteredProducts() {
      const searchQuery = searchInput.value;
      const categoryId = categoryFilter.value;
  
      // URLSearchParams encodes the text, so searches with & or # work.
      const params = new URLSearchParams({ search: searchQuery, category: categoryId });
      fetch(`${window.APP_URLS.filterShop}?${params}`)
        .then((response) => response.json())
        .then((data) => {
          productContainer.innerHTML = data.html;
        })
        .catch((error) => console.error("Error fetching products:", error));
    }
  
    searchInput.addEventListener("input", fetchFilteredProducts);
    categoryFilter.addEventListener("change", fetchFilteredProducts);
  });
  