$(document).ready(function () {
    const placeholderImg = $('body').data('placeholder-img') || '/static/img/comic-placeholder.svg';

    // ---------- Helpers ----------
    function escapeHtml(text) {
        return $('<div>').text(text == null ? '' : String(text)).html();
    }

    function showToast(message, variant = 'success') {
        const bgMap = {
            success: 'text-bg-success',
            danger: 'text-bg-danger',
            warning: 'text-bg-warning',
            info: 'text-bg-dark',
        };
        const bgClass = bgMap[variant] || 'text-bg-dark';
        const $container = $('#toast-container');
        if (!$container.length) return;

        const $toast = $(`
            <div class="toast align-items-center ${bgClass} border-0 shadow" role="alert" aria-live="assertive" aria-atomic="true">
                <div class="d-flex">
                    <div class="toast-body">${escapeHtml(message)}</div>
                    <button type="button" class="btn-close ${variant === 'warning' ? '' : 'btn-close-white'} me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
                </div>
            </div>
        `);
        $container.append($toast);
        const bsToast = new bootstrap.Toast($toast[0], { delay: 3200 });
        $toast.on('hidden.bs.toast', function () {
            $(this).remove();
        });
        bsToast.show();
    }

    function showInlineAlert($target, message, variant = 'danger') {
        if (!$target.length) return;
        $target
            .removeClass('d-none alert-success alert-danger alert-warning alert-info')
            .addClass(`alert alert-${variant}`)
            .text(message);
    }

    function updateNavBadges(cartCount, wishlistCount) {
        if (typeof cartCount === 'number') {
            $('#nav-cart-badge, #nav-cart-badge-mobile').each(function () {
                $(this).text(cartCount);
                if (cartCount > 0) $(this).show(); else $(this).hide();
            });
        }
        if (typeof wishlistCount === 'number') {
            const $w = $('#nav-wishlist-badge');
            $w.html(`&#9829; ${wishlistCount}`);
            if (wishlistCount > 0) $w.show(); else $w.hide();

            const $wm = $('#nav-wishlist-menu-badge');
            $wm.text(wishlistCount);
            if (wishlistCount > 0) $wm.show(); else $wm.hide();
        }
    }

    function redirectToLogin() {
        const current = window.location.pathname + window.location.search;
        window.location.href = `/login.html?next=${encodeURIComponent(current)}`;
    }

    function apiRequest(url, method = 'GET', data = null) {
        const opts = {
            url: url,
            method: method,
            dataType: 'json',
        };
        if (data !== null) {
            opts.contentType = 'application/json';
            opts.data = JSON.stringify(data);
        }
        return $.ajax(opts);
    }

    function handleApiError(xhr, $alertTarget) {
        const res = xhr.responseJSON || {};
        if (xhr.status === 401 && res.login_required) {
            showToast('Please log in to continue.', 'warning');
            setTimeout(redirectToLogin, 650);
            return;
        }
        const msg = res.error || 'Something went wrong. Please try again.';
        if ($alertTarget && $alertTarget.length) {
            showInlineAlert($alertTarget, msg, 'danger');
        } else {
            showToast(msg, 'danger');
        }
    }

    function renderStarsHtml(rating) {
        const num = Number(rating || 4.5);
        const full = Math.floor(num);
        const empty = Math.max(0, 5 - full);
        return `
            <div class="text-warning mb-2 small" aria-label="Rating ${num.toFixed(1)} out of 5">
                ${'&#9733;'.repeat(full)}${'&#9734;'.repeat(empty)}
                <span class="text-muted ms-1">(${num.toFixed(1)})</span>
            </div>
        `;
    }

    function buildComicCardHtml(comic) {
        const isWish = Boolean(comic.is_wishlisted);
        const outOfStock = Number(comic.stock) <= 0;
        const saleBorder = comic.badge === 'SALE' ? 'border-warning border-2' : '';
        const badgeHtml = comic.badge
            ? `<span class="position-absolute top-0 start-0 m-2 badge rounded-pill bg-warning text-dark comic-sale-badge">${escapeHtml(comic.badge)}</span>`
            : '';
        const oldPriceHtml = comic.original_price && Number(comic.original_price) > Number(comic.price)
            ? `<span class="text-muted text-decoration-line-through me-2">₹${escapeHtml(comic.original_price)}</span>`
            : '';
        const stockBadgeHtml = outOfStock
            ? '<span class="badge bg-secondary mb-2 align-self-start">Out of Stock</span>'
            : (Number(comic.stock) <= 5
                ? `<span class="badge bg-danger-subtle text-danger mb-2 align-self-start">Only ${escapeHtml(comic.stock)} left</span>`
                : '');

        return `
            <div class="col-6 col-md-4 col-lg-3 comic-grid-item" data-comic-id="${escapeHtml(comic.id)}">
                <div class="card book-card h-100 position-relative ${saleBorder}">
                    ${badgeHtml}
                    <button type="button"
                            class="btn btn-light btn-sm rounded-circle shadow-sm wishlist-toggle-btn ${isWish ? 'active' : ''}"
                            data-comic-id="${escapeHtml(comic.id)}"
                            aria-label="${isWish ? 'Remove from wishlist' : 'Add to wishlist'}"
                            title="${isWish ? 'Remove from wishlist' : 'Add to wishlist'}">
                        <span class="heart-icon">${isWish ? '&#9829;' : '&#9825;'}</span>
                    </button>
                    <a href="/comic/${encodeURIComponent(comic.id)}" class="text-decoration-none">
                        <img src="${escapeHtml(comic.image_url)}"
                             class="card-img-top"
                             alt="${escapeHtml(comic.title)}"
                             onerror="this.onerror=null;this.src='${escapeHtml(placeholderImg)}';">
                    </a>
                    <div class="card-body d-flex flex-column">
                        <div class="small text-muted fw-bold mb-1">${escapeHtml(comic.category)}</div>
                        <h5 class="card-title mb-1">
                            <a href="/comic/${encodeURIComponent(comic.id)}" class="text-decoration-none card-title-link">${escapeHtml(comic.title)}</a>
                        </h5>
                        ${renderStarsHtml(comic.rating)}
                        <p class="card-text text-danger fw-bold mb-2">${oldPriceHtml}₹${escapeHtml(comic.price)}</p>
                        ${stockBadgeHtml}
                        <div class="mt-auto d-grid gap-2">
                            <button type="button"
                                    class="btn btn-primary btn-sm w-100 add-to-cart-btn"
                                    data-comic-id="${escapeHtml(comic.id)}"
                                    ${outOfStock ? 'disabled' : ''}>
                                ${outOfStock ? 'Out of Stock' : 'Add to Cart'}
                            </button>
                            <a href="/checkout.html?buy_now=${encodeURIComponent(comic.id)}&qty=1"
                               class="btn btn-warning btn-sm w-100 buy-now-btn ${outOfStock ? 'disabled' : ''}"
                               ${outOfStock ? 'aria-disabled="true" tabindex="-1"' : ''}>
                                Buy Now
                            </a>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    // ---------- Login Role Toggle ----------
    function applyLoginRole(role) {
        const isAdmin = role === 'admin';
        $('#login-role-input').val(isAdmin ? 'admin' : 'user');
        $('.login-role-btn').removeClass('active');
        $(`.login-role-btn[data-role="${isAdmin ? 'admin' : 'user'}"]`).addClass('active');
        $('#login-heading').text(isAdmin ? 'Admin Login' : 'Welcome Back');
        $('#login-submit-btn').text(isAdmin ? 'Login as Admin' : 'Login');
        $('#login-email').attr('placeholder', isAdmin ? 'admin@comichaven.local' : 'name@example.com');
        $('#login-register-hint').toggle(!isAdmin);
        $('#auth-alert').addClass('d-none');
    }

    if ($('.login-role-btn').length) {
        applyLoginRole($('#login-role-input').val() || 'user');
        $('.login-role-btn').on('click', function () {
            applyLoginRole($(this).data('role'));
        });
    }

    // ---------- Auth Forms ----------
    $('#login-form').on('submit', function (e) {
        e.preventDefault();
        const $form = $(this);
        const $btn = $form.find('button[type="submit"]').prop('disabled', true);
        const $alert = $('#auth-alert');

        apiRequest('/api/login', 'POST', {
            email: $form.find('[name="email"]').val(),
            password: $form.find('[name="password"]').val(),
            role: $form.find('[name="role"]').val() || 'user',
            next: $form.find('[name="next"]').val() || '',
        })
            .done(function (res) {
                showToast(res.message || 'Logged in!', 'success');
                window.location.href = res.redirect || '/';
            })
            .fail(function (xhr) {
                handleApiError(xhr, $alert);
                $btn.prop('disabled', false);
            });
    });

    $('#register-form').on('submit', function (e) {
        e.preventDefault();
        const $form = $(this);
        const $alert = $('#auth-alert');
        const password = $form.find('[name="password"]').val();
        const confirmPassword = $form.find('[name="confirm_password"]').val();

        if (password !== confirmPassword) {
            showInlineAlert($alert, 'Passwords do not match.', 'danger');
            return;
        }

        const $btn = $form.find('button[type="submit"]').prop('disabled', true);
        apiRequest('/api/register', 'POST', {
            full_name: $form.find('[name="full_name"]').val(),
            email: $form.find('[name="email"]').val(),
            phone: $form.find('[name="phone"]').val(),
            password: password,
            confirm_password: confirmPassword,
            next: $form.find('[name="next"]').val() || '',
        })
            .done(function (res) {
                showToast(res.message || 'Account created!', 'success');
                window.location.href = res.redirect || '/';
            })
            .fail(function (xhr) {
                handleApiError(xhr, $alert);
                $btn.prop('disabled', false);
            });
    });

    $('#nav-logout-link').on('click', function (e) {
        e.preventDefault();
        apiRequest('/api/logout', 'POST')
            .done(function (res) {
                window.location.href = res.redirect || '/';
            })
            .fail(function () {
                window.location.href = '/logout';
            });
    });

    // ---------- Contact Form ----------
    $('#contact-form').on('submit', function (e) {
        e.preventDefault();
        const $form = $(this);
        const $alert = $('#contact-alert');
        const $btn = $form.find('button[type="submit"]').prop('disabled', true);

        apiRequest('/api/contact', 'POST', {
            full_name: $form.find('[name="full_name"]').val(),
            email: $form.find('[name="email"]').val(),
            message: $form.find('[name="message"]').val(),
        })
            .done(function (res) {
                showInlineAlert($alert, res.message || 'Message saved!', 'success');
                showToast('Message sent successfully!', 'success');
                $form[0].reset();
            })
            .fail(function (xhr) {
                handleApiError(xhr, $alert);
            })
            .always(function () {
                $btn.prop('disabled', false);
            });
    });

    // ---------- Add to Cart (Delegated) ----------
    $(document).on('click', '.add-to-cart-btn', function () {
        const $btn = $(this);
        const comicId = $btn.data('comic-id');
        if (!comicId) return;

        let qty = 1;
        const qtyInputSelector = $btn.data('qty-input');
        if (qtyInputSelector && $(qtyInputSelector).length) {
            qty = parseInt($(qtyInputSelector).val(), 10) || 1;
        }

        $btn.prop('disabled', true);
        apiRequest('/api/cart/add', 'POST', { comic_id: comicId, quantity: qty })
            .done(function (res) {
                updateNavBadges(res.cart_count, res.wishlist_count);
                showToast(res.message || 'Added to cart!', 'success');
            })
            .fail(function (xhr) {
                handleApiError(xhr);
            })
            .always(function () {
                $btn.prop('disabled', false);
            });
    });

    // ---------- Comic Detail Qty & Buy Now ----------
    $(document).on('click', '.detail-qty-btn', function () {
        const $input = $('#detail-qty-input');
        if (!$input.length) return;
        const max = parseInt($input.attr('max'), 10) || 99;
        let val = parseInt($input.val(), 10) || 1;
        val += parseInt($(this).data('delta'), 10);
        val = Math.max(1, Math.min(val, max));
        $input.val(val);
        const $buyNow = $('#detail-buy-now-btn');
        if ($buyNow.length) {
            $buyNow.attr('href', `/checkout.html?buy_now=${encodeURIComponent($buyNow.data('comic-id'))}&qty=${val}`);
        }
    });

    $('#detail-qty-input').on('change input', function () {
        const max = parseInt($(this).attr('max'), 10) || 99;
        let val = parseInt($(this).val(), 10) || 1;
        val = Math.max(1, Math.min(val, max));
        $(this).val(val);
        const $buyNow = $('#detail-buy-now-btn');
        if ($buyNow.length) {
            $buyNow.attr('href', `/checkout.html?buy_now=${encodeURIComponent($buyNow.data('comic-id'))}&qty=${val}`);
        }
    });

    // ---------- Wishlist Toggle & Move to Cart ----------
    $(document).on('click', '.wishlist-toggle-btn', function (e) {
        e.preventDefault();
        const $btn = $(this);
        const comicId = $btn.data('comic-id');
        if (!comicId) return;

        apiRequest('/api/wishlist/toggle', 'POST', { comic_id: comicId })
            .done(function (res) {
                updateNavBadges(res.cart_count, res.wishlist_count);
                const $allMatching = $(`.wishlist-toggle-btn[data-comic-id="${comicId}"]`);
                if (res.wishlisted) {
                    $allMatching.addClass('active').attr('title', 'Remove from wishlist').attr('aria-label', 'Remove from wishlist');
                    $allMatching.find('.heart-icon').html('&#9829;');
                    if ($allMatching.find('.wishlist-label').length) {
                        $allMatching.find('.wishlist-label').text('Wishlisted');
                    }
                    showToast(res.message, 'success');
                } else {
                    $allMatching.removeClass('active').attr('title', 'Add to wishlist').attr('aria-label', 'Add to wishlist');
                    $allMatching.find('.heart-icon').html('&#9825;');
                    if ($allMatching.find('.wishlist-label').length) {
                        $allMatching.find('.wishlist-label').text('Add to Wishlist');
                    }
                    showToast(res.message, 'info');
                    if ($('#wishlist-grid').length) {
                        const $cardCol = $btn.closest('.wishlist-item-col');
                        $cardCol.fadeOut('fast', function () {
                            $(this).remove();
                            if ($('#wishlist-grid .wishlist-item-col').length === 0) {
                                $('#wishlist-grid').addClass('d-none');
                                $('#wishlist-empty').removeClass('d-none');
                            }
                        });
                    }
                }
            })
            .fail(function (xhr) {
                handleApiError(xhr);
            });
    });

    $(document).on('click', '.move-to-cart-btn', function () {
        const $btn = $(this);
        const comicId = $btn.data('comic-id');
        $btn.prop('disabled', true);

        apiRequest('/api/wishlist/move-to-cart', 'POST', { comic_id: comicId })
            .done(function (res) {
                updateNavBadges(res.cart_count, res.wishlist_count);
                showToast(res.message || 'Moved to cart!', 'success');
                $btn.closest('.wishlist-item-col').fadeOut('fast', function () {
                    $(this).remove();
                    if ($('#wishlist-grid .wishlist-item-col').length === 0) {
                        $('#wishlist-grid').addClass('d-none');
                        $('#wishlist-empty').removeClass('d-none');
                    }
                });
            })
            .fail(function (xhr) {
                handleApiError(xhr);
                $btn.prop('disabled', false);
            });
    });

    // ---------- Products Live Filtering & Search ----------
    const $catalogGrid = $('#products-grid');
    if ($catalogGrid.length) {
        let activeCategory = $('#filter-category').val() || 'all';

        function fetchFilteredComics() {
            const q = $('#catalog-search-input').val().trim();
            const sort = $('#filter-sort').val() || 'featured';
            const inStock = $('#filter-in-stock').is(':checked') ? '1' : '';
            const onSale = $('#filter-on-sale').is(':checked') ? '1' : '';

            const params = new URLSearchParams();
            if (q) params.set('q', q);
            if (activeCategory && activeCategory !== 'all') params.set('category', activeCategory);
            if (sort && sort !== 'featured') params.set('sort', sort);
            if (inStock) params.set('in_stock', '1');
            if (onSale) params.set('on_sale', '1');

            const newUrl = params.toString() ? `/products.html?${params.toString()}` : '/products.html';
            window.history.replaceState({}, '', newUrl);
            $('#navbar-search-input').val(q);

            apiRequest(`/api/comics?${params.toString()}`, 'GET')
                .done(function (comics) {
                    $('#products-count').text(`${comics.length} comic${comics.length === 1 ? '' : 's'} found`);
                    if (!comics.length) {
                        $catalogGrid.empty().addClass('d-none');
                        $('#products-empty').removeClass('d-none');
                        return;
                    }
                    $('#products-empty').addClass('d-none');
                    $catalogGrid.removeClass('d-none').html(comics.map(buildComicCardHtml).join(''));
                })
                .fail(function (xhr) {
                    handleApiError(xhr);
                });
        }

        $('.filter-chip').on('click', function () {
            $('.filter-chip').removeClass('active');
            $(this).addClass('active');
            activeCategory = $(this).data('category');
            $('#filter-category').val(activeCategory);
            fetchFilteredComics();
        });

        $('#filter-sort, #filter-in-stock, #filter-on-sale').on('change', fetchFilteredComics);

        let searchTimer = null;
        $('#catalog-search-input').on('input', function () {
            clearTimeout(searchTimer);
            searchTimer = setTimeout(fetchFilteredComics, 260);
        });

        $('#catalog-filter-form').on('submit', function (e) {
            e.preventDefault();
            fetchFilteredComics();
        });

        $('#reset-filters-btn').on('click', function () {
            $('#catalog-search-input').val('');
            $('#navbar-search-input').val('');
            $('#filter-sort').val('featured');
            $('#filter-in-stock').prop('checked', false);
            $('#filter-on-sale').prop('checked', false);
            activeCategory = 'all';
            $('#filter-category').val('all');
            $('.filter-chip').removeClass('active');
            $('.filter-chip[data-category="all"]').addClass('active');
            fetchFilteredComics();
        });

        $('#navbar-search-form').on('submit', function (e) {
            e.preventDefault();
            $('#catalog-search-input').val($('#navbar-search-input').val());
            fetchFilteredComics();
        });
    }

    // ---------- Cart Quantity & Remove ----------
    function updateCartSummaryUI(res) {
        updateNavBadges(res.cart_count);
        $('#cart-subtotal').text(`₹${res.subtotal}`);
        $('#cart-total').text(`₹${res.total}`);
        $('#cart-shipping').text(res.shipping_fee === 0 ? 'FREE' : `₹${res.shipping_fee}`);

        if (res.savings > 0) {
            $('#cart-savings-row').removeClass('d-none');
            $('#cart-savings').text(`-₹${res.savings}`);
        } else {
            $('#cart-savings-row').addClass('d-none');
        }

        if (res.subtotal > 0 && res.free_shipping_gap > 0) {
            $('#cart-shipping-note').text(`Add ₹${res.free_shipping_gap} more for FREE delivery!`);
        } else if (res.subtotal >= res.free_shipping_threshold) {
            $('#cart-shipping-note').text('Yay! You unlocked FREE delivery.');
        }

        if (Array.isArray(res.items)) {
            res.items.forEach(function (item) {
                const $row = $(`tr[data-item-id="${item.item_id}"]`);
                $row.find('.qty-value').text(item.quantity);
                $row.find('.line-subtotal').text(`₹${item.subtotal}`);
                $row.find('.cart-qty-btn[data-delta="-1"]').prop('disabled', item.quantity <= 1);
                $row.find('.cart-qty-btn[data-delta="1"]').prop('disabled', item.quantity >= item.stock);
            });
            if (res.items.length === 0) {
                $('#cart-content').addClass('d-none');
                $('#cart-empty').removeClass('d-none');
            }
        }
    }

    $(document).on('click', '.cart-qty-btn', function () {
        const $btn = $(this);
        const $row = $btn.closest('tr[data-item-id]');
        const itemId = $row.data('item-id');
        const currentQty = parseInt($row.find('.qty-value').text(), 10) || 1;
        const delta = parseInt($btn.data('delta'), 10);
        const newQty = currentQty + delta;
        if (newQty < 1) return;

        $row.find('.cart-qty-btn').prop('disabled', true);
        apiRequest(`/api/cart/${itemId}`, 'PATCH', { quantity: newQty })
            .done(function (res) {
                updateCartSummaryUI(res);
                if (res.clamped) {
                    showToast(res.message, 'warning');
                }
            })
            .fail(function (xhr) {
                handleApiError(xhr);
            });
    });

    $(document).on('click', '.remove-item-btn', function () {
        const $btn = $(this);
        const $row = $btn.closest('tr[data-item-id]');
        const itemId = $row.data('item-id');
        if (!itemId) return;

        $btn.prop('disabled', true);
        apiRequest(`/api/cart/${itemId}`, 'DELETE')
            .done(function (res) {
                $row.fadeOut('fast', function () {
                    $(this).remove();
                    updateCartSummaryUI(res);
                });
                showToast(res.message || 'Removed from cart.', 'info');
            })
            .fail(function (xhr) {
                handleApiError(xhr);
                $btn.prop('disabled', false);
            });
    });

    // ---------- Checkout Page ----------
    if ($('#checkout-form').length) {
        function syncAddressSelection() {
            const val = $('input[name="selected_address"]:checked').val();
            $('.address-option-card').removeClass('selected');
            $('input[name="selected_address"]:checked').closest('.address-option-card').addClass('selected');
            if (val === 'new') {
                $('#new-address-fields').removeClass('d-none');
                $('#new-address-fields input[data-required="true"]').prop('required', true);
            } else {
                $('#new-address-fields').addClass('d-none');
                $('#new-address-fields input[data-required="true"]').prop('required', false);
            }
        }

        function syncPaymentSelection() {
            const method = $('input[name="payment_method"]:checked').val();
            $('#payment-upi-box').toggleClass('d-none', method !== 'UPI');
            $('#payment-card-box').toggleClass('d-none', method !== 'Card');
        }

        $(document).on('change', 'input[name="selected_address"]', syncAddressSelection);
        $(document).on('change', 'input[name="payment_method"]', syncPaymentSelection);
        syncAddressSelection();
        syncPaymentSelection();

        $(document).on('click', '.delete-address-btn', function (e) {
            e.preventDefault();
            e.stopPropagation();
            const $btn = $(this);
            const addrId = $btn.data('address-id');
            apiRequest(`/api/addresses/${addrId}`, 'DELETE')
                .done(function (res) {
                    showToast(res.message || 'Address removed.', 'info');
                    $btn.closest('.address-option-wrap').fadeOut('fast', function () {
                        $(this).remove();
                        if ($('input[name="selected_address"]:checked').length === 0) {
                            $('#addr-radio-new').prop('checked', true);
                            syncAddressSelection();
                        }
                    });
                })
                .fail(function (xhr) {
                    handleApiError(xhr);
                });
        });

        $('#checkout-form').on('submit', function (e) {
            e.preventDefault();
            const $alert = $('#checkout-alert').addClass('d-none');
            const selectedAddr = $('input[name="selected_address"]:checked').val();
            const paymentMethod = $('input[name="payment_method"]:checked').val() || 'COD';

            const payload = {
                payment_method: paymentMethod,
            };

            if (selectedAddr && selectedAddr !== 'new') {
                payload.address_id = parseInt(selectedAddr, 10);
            } else {
                payload.address = {
                    recipient_name: $('#addr_name').val(),
                    phone: $('#addr_phone').val(),
                    street: $('#addr_street').val(),
                    landmark: $('#addr_landmark').val(),
                    city: $('#addr_city').val(),
                    state: $('#addr_state').val(),
                    pincode: $('#addr_pincode').val(),
                    is_default: $('#addr_default').is(':checked'),
                };
                payload.save_address = $('#addr_save').is(':checked');
            }

            const bnComicId = $('#buy-now-comic-id').val();
            const bnQty = $('#buy-now-qty').val();
            if (bnComicId) {
                payload.buy_now = {
                    comic_id: parseInt(bnComicId, 10),
                    quantity: parseInt(bnQty, 10) || 1,
                };
            }

            const $submitBtn = $('#place-order-btn').prop('disabled', true).text('Placing Order...');
            apiRequest('/api/checkout', 'POST', payload)
                .done(function (res) {
                    updateNavBadges(res.cart_count, res.wishlist_count);
                    const order = res.order;
                    showToast(res.message || 'Order placed!', 'success');

                    const itemsHtml = order.items.map(function (it) {
                        return `
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                <div>
                                    <div class="fw-bold">${escapeHtml(it.title_snapshot)}</div>
                                    <div class="small text-muted">Qty: ${escapeHtml(it.quantity)} × ₹${escapeHtml(it.price_snapshot)}</div>
                                </div>
                                <span class="fw-bold text-danger">₹${escapeHtml(it.line_total)}</span>
                            </li>
                        `;
                    }).join('');

                    const landmarkLine = order.ship_landmark ? `, ${escapeHtml(order.ship_landmark)}` : '';
                    const receiptHtml = `
                        <div class="row justify-content-center">
                            <div class="col-lg-8">
                                <div class="card p-4 p-md-5 text-center">
                                    <div class="display-4 mb-2">&#9989;</div>
                                    <h2 class="fw-bold mb-1">Order Confirmed!</h2>
                                    <p class="text-secondary mb-3">Thank you for shopping with Comic Haven. Your comics are being packed with care.</p>
                                    <div class="d-inline-block bg-light rounded-pill px-4 py-2 mb-4 border">
                                        <span class="text-muted">Order ID:</span>
                                        <span class="fw-bold text-dark ms-1">${escapeHtml(order.order_code)}</span>
                                    </div>
                                    <div class="text-start row g-3 mb-4">
                                        <div class="col-md-6">
                                            <div class="p-3 bg-light rounded h-100">
                                                <div class="fw-bold mb-1">Delivering To</div>
                                                <div class="fw-bold text-dark">${escapeHtml(order.ship_name)}</div>
                                                <div class="small">${escapeHtml(order.ship_street)}${landmarkLine}</div>
                                                <div class="small">${escapeHtml(order.ship_city)}, ${escapeHtml(order.ship_state)} - ${escapeHtml(order.ship_pincode)}</div>
                                                <div class="small mt-1">Phone: ${escapeHtml(order.ship_phone)}</div>
                                            </div>
                                        </div>
                                        <div class="col-md-6">
                                            <div class="p-3 bg-light rounded h-100">
                                                <div class="fw-bold mb-1">Delivery &amp; Payment</div>
                                                <div class="small">Estimated Delivery: <span class="fw-bold">${escapeHtml(order.estimated_delivery)}</span></div>
                                                <div class="small mt-1">Method: <span class="fw-bold">${escapeHtml(order.payment_method)}</span></div>
                                                <div class="small mt-1">Payment Status: <span class="fw-bold">${escapeHtml(order.payment_status)}</span></div>
                                                <div class="small mt-1">Total Paid/Due: <span class="fw-bold text-danger">₹${escapeHtml(order.total_amount)}</span></div>
                                            </div>
                                        </div>
                                    </div>
                                    <ul class="list-group text-start mb-4">${itemsHtml}</ul>
                                    <div class="d-flex justify-content-center gap-3 flex-wrap">
                                        <a href="/orders.html" class="btn btn-primary px-4">View My Orders</a>
                                        <a href="/products.html" class="btn btn-warning px-4">Continue Shopping</a>
                                    </div>
                                </div>
                            </div>
                        </div>
                    `;
                    $('#checkout-wrapper').fadeOut('fast', function () {
                        $(this).html(receiptHtml).fadeIn('fast');
                        window.scrollTo({ top: 0, behavior: 'smooth' });
                    });
                })
                .fail(function (xhr) {
                    handleApiError(xhr, $alert);
                    $submitBtn.prop('disabled', false).text('Place Order');
                });
        });
    }

    // ---------- Orders Cancel ----------
    $(document).on('click', '.cancel-order-btn', function () {
        const $btn = $(this);
        const orderId = $btn.data('order-id');
        if (!window.confirm('Are you sure you want to cancel this order?')) return;

        $btn.prop('disabled', true);
        apiRequest(`/api/orders/${orderId}/cancel`, 'POST')
            .done(function (res) {
                const $card = $btn.closest('.order-card');
                $card.find('.order-status-pill')
                    .removeClass('bg-success bg-warning text-dark')
                    .addClass('bg-secondary')
                    .text('Cancelled');
                $btn.fadeOut('fast', function () {
                    $(this).remove();
                });
                showToast(res.message || 'Order cancelled.', 'info');
            })
            .fail(function (xhr) {
                handleApiError(xhr);
                $btn.prop('disabled', false);
            });
    });

    // ---------- Admin Dashboard Controls ----------
    $('#adminTabs button[data-bs-toggle="pill"]').on('shown.bs.tab', function () {
        $('#adminTabs button').removeClass('active');
        $(this).addClass('active');
    });

    function applyAdminSummary(s) {
        if (!s) return;
        $('#admin-stat-comics').text(s.total_comics);
        $('#tab-count-comics').text(s.total_comics);
        $('#admin-stat-units').text(s.total_units);
        $('#admin-stat-low-stock').text(s.low_stock);
        $('#admin-stat-out-stock').text(s.out_of_stock);
        $('#admin-stat-customers').text(s.total_customers);
        $('#admin-stat-revenue').text(`₹${s.revenue}`);
        $('#admin-stat-orders').text(`${s.total_orders} order${s.total_orders === 1 ? '' : 's'}`);
    }

    function refreshAdminSummary(summary) {
        if (summary) {
            applyAdminSummary(summary);
            return;
        }
        $.ajax({ url: '/api/admin/summary', method: 'GET', dataType: 'json', cache: false })
            .done(applyAdminSummary);
    }

    function applyAdminRowStockHighlight($row, stock) {
        const num = parseInt(stock, 10) || 0;
        $row.removeClass('table-danger table-warning');
        if (num === 0) $row.addClass('table-danger');
        else if (num <= 5) $row.addClass('table-warning');
    }

    function filterAdminInventory() {
        const q = ($('#admin-inventory-search').val() || '').trim().toLowerCase();
        const cat = ($('#admin-inventory-category').val() || 'all').toLowerCase();
        const stockFilter = $('#admin-inventory-stock-filter').val() || 'all';
        let visible = 0;

        $('#admin-inventory-body tr[data-comic-id]').each(function () {
            const $row = $(this);
            const title = String($row.data('title') || '').toLowerCase();
            const author = String($row.data('author') || '').toLowerCase();
            const rowCat = String($row.data('category') || '').toLowerCase();
            const stock = parseInt($row.find('.admin-stock').val(), 10) || 0;

            const matchesQuery = !q || title.includes(q) || author.includes(q) || rowCat.includes(q);
            const matchesCat = cat === 'all' || rowCat === cat;
            let matchesStock = true;
            if (stockFilter === 'in') matchesStock = stock > 5;
            else if (stockFilter === 'low') matchesStock = stock > 0 && stock <= 5;
            else if (stockFilter === 'out') matchesStock = stock === 0;

            const show = matchesQuery && matchesCat && matchesStock;
            $row.toggle(show);
            if (show) visible += 1;
        });
        $('#admin-inventory-count').text(`${visible} shown`);
    }

    if ($('#admin-inventory-body').length) {
        $('#admin-inventory-search').on('input', filterAdminInventory);
        $('#admin-inventory-category, #admin-inventory-stock-filter').on('change', filterAdminInventory);
    }

    $(document).on('click', '.admin-save-comic-btn', function () {
        const $btn = $(this);
        const $row = $btn.closest('tr[data-comic-id]');
        const comicId = $row.data('comic-id');

        $btn.prop('disabled', true).text('...');
        apiRequest(`/api/admin/comics/${comicId}`, 'PATCH', {
            price: $row.find('.admin-price').val(),
            original_price: $row.find('.admin-orig-price').val(),
            stock: $row.find('.admin-stock').val(),
            badge: $row.find('.admin-badge').val(),
            featured: $row.find('.admin-featured').is(':checked'),
        })
            .done(function (res) {
                showToast(res.message || 'Comic updated!', 'success');
                if (res.comic) {
                    $row.find('.admin-orig-price').val(res.comic.original_price || '');
                    applyAdminRowStockHighlight($row, res.comic.stock);
                }
                refreshAdminSummary(res.summary);
                filterAdminInventory();
            })
            .fail(function (xhr) {
                handleApiError(xhr);
            })
            .always(function () {
                $btn.prop('disabled', false).text('Save');
            });
    });

    $(document).on('click', '.admin-edit-comic-btn', function () {
        const $row = $(this).closest('tr[data-comic-id]');
        $('#admin-edit-comic-alert').addClass('d-none');
        $('#edit-comic-id').val($row.data('comic-id'));
        $('#edit-comic-title').val($row.data('title'));
        $('#edit-comic-author').val($row.data('author'));
        $('#edit-comic-publisher').val($row.data('publisher'));
        $('#edit-comic-category').val($row.data('category'));
        $('#edit-comic-description').val($row.data('description'));
        $('#edit-comic-rating').val($row.data('rating'));
        $('#edit-comic-image-url').val($row.data('image-url'));
        $('#edit-comic-price').val($row.find('.admin-price').val());
        $('#edit-comic-orig-price').val($row.find('.admin-orig-price').val());
        $('#edit-comic-stock').val($row.find('.admin-stock').val());
        $('#edit-comic-badge').val($row.find('.admin-badge').val());
        $('#edit-comic-featured').prop('checked', $row.find('.admin-featured').is(':checked'));

        const modal = bootstrap.Modal.getOrCreateInstance(document.getElementById('editComicModal'));
        modal.show();
    });

    $('#admin-edit-comic-form').on('submit', function (e) {
        e.preventDefault();
        const comicId = $('#edit-comic-id').val();
        const $alert = $('#admin-edit-comic-alert').addClass('d-none');
        const $btn = $(this).find('button[type="submit"]').prop('disabled', true);

        apiRequest(`/api/admin/comics/${comicId}`, 'PATCH', {
            title: $('#edit-comic-title').val(),
            author: $('#edit-comic-author').val(),
            publisher: $('#edit-comic-publisher').val(),
            category: $('#edit-comic-category').val(),
            description: $('#edit-comic-description').val(),
            rating: $('#edit-comic-rating').val(),
            image_url: $('#edit-comic-image-url').val(),
            price: $('#edit-comic-price').val(),
            original_price: $('#edit-comic-orig-price').val(),
            stock: $('#edit-comic-stock').val(),
            badge: $('#edit-comic-badge').val(),
            featured: $('#edit-comic-featured').is(':checked'),
        })
            .done(function (res) {
                const c = res.comic;
                const $row = $(`#admin-inventory-body tr[data-comic-id="${comicId}"]`);
                $row.data('title', c.title)
                    .data('author', c.author)
                    .data('publisher', c.publisher)
                    .data('category', c.category)
                    .data('description', c.description)
                    .data('rating', c.rating)
                    .data('image-url', c.image_url);
                $row.find('.row-comic-title').text(c.title);
                $row.find('.row-comic-author').text(c.author);
                $row.find('.row-comic-category').text(c.category);
                $row.find('img.cart-thumb').attr('src', c.image_url);
                $row.find('.admin-price').val(c.price);
                $row.find('.admin-orig-price').val(c.original_price || '');
                $row.find('.admin-stock').val(c.stock);
                $row.find('.admin-badge').val(c.badge || '');
                $row.find('.admin-featured').prop('checked', Boolean(c.featured));
                applyAdminRowStockHighlight($row, c.stock);
                refreshAdminSummary(res.summary);
                filterAdminInventory();
                bootstrap.Modal.getOrCreateInstance(document.getElementById('editComicModal')).hide();
                showToast(res.message || 'Comic updated!', 'success');
            })
            .fail(function (xhr) {
                handleApiError(xhr, $alert);
            })
            .always(function () {
                $btn.prop('disabled', false);
            });
    });

    $(document).on('click', '.admin-delete-comic-btn', function () {
        const $btn = $(this);
        const $row = $btn.closest('tr[data-comic-id]');
        const comicId = $row.data('comic-id');
        const title = $row.data('title');
        if (!window.confirm(`Delete '${title}' from the catalog?`)) return;

        $btn.prop('disabled', true);
        apiRequest(`/api/admin/comics/${comicId}`, 'DELETE')
            .done(function (res) {
                $row.fadeOut('fast', function () {
                    $(this).remove();
                    refreshAdminSummary(res.summary);
                    filterAdminInventory();
                });
                showToast(res.message || 'Comic deleted.', 'info');
            })
            .fail(function (xhr) {
                handleApiError(xhr);
                $btn.prop('disabled', false);
            });
    });

    $('#admin-add-comic-form').on('submit', function (e) {
        e.preventDefault();
        const $form = $(this);
        const $alert = $('#admin-add-comic-alert').addClass('d-none');
        const $btn = $form.find('button[type="submit"]').prop('disabled', true);

        apiRequest('/api/admin/comics', 'POST', {
            title: $form.find('[name="title"]').val(),
            author: $form.find('[name="author"]').val(),
            publisher: $form.find('[name="publisher"]').val(),
            category: $form.find('[name="category"]').val(),
            rating: $form.find('[name="rating"]').val(),
            price: $form.find('[name="price"]').val(),
            original_price: $form.find('[name="original_price"]').val(),
            stock: $form.find('[name="stock"]').val(),
            badge: $form.find('[name="badge"]').val(),
            image_url: $form.find('[name="image_url"]').val(),
            description: $form.find('[name="description"]').val(),
            featured: $form.find('[name="featured"]').is(':checked'),
        })
            .done(function (res) {
                showToast(res.message || 'Comic added!', 'success');
                setTimeout(function () {
                    window.location.reload();
                }, 600);
            })
            .fail(function (xhr) {
                handleApiError(xhr, $alert);
                $btn.prop('disabled', false);
            });
    });

    $(document).on('click', '.admin-update-order-btn', function () {
        const $btn = $(this);
        const $card = $btn.closest('.admin-order-card');
        const orderId = $card.data('order-id');
        const status = $card.find('.admin-order-status-select').val();

        $btn.prop('disabled', true);
        apiRequest(`/api/admin/orders/${orderId}/status`, 'PATCH', { status: status })
            .done(function (res) {
                showToast(res.message || 'Order status updated!', 'success');
                const $pill = $card.find('.order-status-pill');
                $pill.removeClass('bg-success bg-secondary bg-warning text-dark').text(status);
                if (status === 'Delivered') {
                    $pill.addClass('bg-success');
                } else if (status === 'Cancelled') {
                    $pill.addClass('bg-secondary');
                    $card.find('.admin-order-status-select, .admin-update-order-btn').prop('disabled', true);
                } else {
                    $pill.addClass('bg-warning text-dark');
                }
                refreshAdminSummary(res.summary);
            })
            .fail(function (xhr) {
                handleApiError(xhr);
            })
            .always(function () {
                if (status !== 'Cancelled') {
                    $btn.prop('disabled', false);
                }
            });
    });
});
