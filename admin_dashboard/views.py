from django.shortcuts import render,redirect,get_object_or_404
from product.forms import CategoryForm,ProductsForm,ProductImageFormSet,ProductVariantForm,ProductImageUpdateFormSet
from product.models import Category,products,productImages,ProductVariant
from accounts.models import User_Details
from orders.models import Coupons
from home.models import Banner
from orders.forms import CouponForm
from home.forms import BannerForms
from django.core.paginator import Paginator
from django.contrib import messages
from payment.models import Order,Wallet
from django.db import transaction
from django.db.models import ProtectedError
import logging

logger = logging.getLogger(__name__)
from django.views.decorators.http import require_POST
from .decorators import staff_required


@staff_required
def admin_dashboard(request):
    return render(request,'dashboard/dashboard.html')


@staff_required
def user_management_view(request):
    users = User_Details.objects.all()  
    return render(request, 'dashboard/user_management.html',{'users': users}) 


@staff_required
@require_POST
def block_user(request, uid):
    user = get_object_or_404(User_Details, uid=uid)
    # An admin must not be able to lock themselves (or a superuser) out.
    if user == request.user or user.is_superuser:
        messages.error(request, "You cannot block this account.")
        return redirect('user_management')
    user.is_active = False
    user.save()
    return redirect('user_management')


@staff_required
@require_POST
def unblock_user(request, uid):
    user = get_object_or_404(User_Details, uid=uid)
    user.is_active = True
    user.save()
    return redirect('user_management')



@staff_required
def category_management_view(request):
    categories = Category.objects.all()  
    return render(request, 'dashboard/category_management.html',{'categories': categories})


@staff_required
def product_management_view(request):
  
    # Ordered (so pagination is stable) and with related rows loaded up front.
    products_list = (products.objects.select_related('category')
                     .prefetch_related('product_images').order_by('-created_date'))
    product_variants = ProductVariant.objects.select_related('product').order_by('product__product_name', 'size')


    product_paginator = Paginator(products_list, 5)
    product_page_number = request.GET.get('product_page')
    product_page_obj = product_paginator.get_page(product_page_number)


    variant_paginator = Paginator(product_variants, 5)
    variant_page_number = request.GET.get('variant_page')
    variant_page_obj = variant_paginator.get_page(variant_page_number)

    context = {
        'product_page_obj': product_page_obj,
        'variant_page_obj': variant_page_obj,
    }

    return render(request, 'dashboard/product_management.html', context)


@staff_required
def add_category(request):
    if request.method == 'POST':
        form = CategoryForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()  
            return redirect('category_management')  
    else:
        form = CategoryForm()

    return render(request, 'dashboard/add_category.html', {'form': form})


@staff_required
def update_category(request, uid):
    category = get_object_or_404(Category, uid=uid)
    if request.method == 'POST':
        form = CategoryForm(request.POST, request.FILES, instance=category)
        if form.is_valid():
            form.save()
            return redirect('category_management')
    else:
        form = CategoryForm(instance=category)
    
    return render(request, 'dashboard/update_category.html', {'form': form, 'category': category})


@staff_required
@require_POST
def delete_category(request, uid):
    category = get_object_or_404(Category, uid=uid)
    try:
        category.delete()
    except ProtectedError:
        messages.error(request, "This category has products that appear in orders, so it cannot be deleted.")
    return redirect('category_management')
    
    


@staff_required
def add_product(request):
    if request.method == 'POST':
        product_form = ProductsForm(request.POST)
        image_formset = ProductImageFormSet(request.POST, request.FILES, queryset=productImages.objects.none())
        if product_form.is_valid() and image_formset.is_valid():

            product =product_form.save()
            
            for form in image_formset.cleaned_data:
                if form:
                    image = form['image']
                    product_image = productImages(product = product, image = image)
                    product_image.save()

            return redirect('product_management') 
    else:
        product_form = ProductsForm()
        image_formset = ProductImageFormSet(queryset=productImages.objects.none())
        
    return render(request, 'dashboard/add_product.html', {'product_form':product_form, 'image_formset':image_formset})


@staff_required
@require_POST
def delete_product(request, uid):
    product = get_object_or_404(products, uid=uid)
    try:
        product.delete()
    except ProtectedError:
        messages.error(request, "This product appears in orders, so it cannot be deleted. Set its stock to 0 instead.")
    return redirect('product_management')


@staff_required
def update_product(request, uid):
    
    product = get_object_or_404(products, uid=uid)
    if request.method == 'POST':
        product_form = ProductsForm(request.POST, request.FILES, instance=product)
        image_formset = ProductImageUpdateFormSet(request.POST, request.FILES, instance=product)
        # Save the image changes too (they used to be silently ignored).
        if product_form.is_valid() and image_formset.is_valid():
            product_form.save()
            image_formset.save()
            return redirect('product_management')
    else:
        product_form = ProductsForm(instance=product)
        image_formset = ProductImageUpdateFormSet(instance=product)
    return render(request, 'dashboard/update_product.html',
                   {'product_form': product_form,
                    'image_formset' : image_formset ,
                    'product': product})



@staff_required
def add_product_variant(request):
    if request.method == 'POST':
        product_variant_form = ProductVariantForm(request.POST)
        if product_variant_form.is_valid():
            product_variant_form.save()
            return redirect('product_management')  # Redirect to the variant management page
    else:
        product_variant_form = ProductVariantForm()
    return render(request, 'dashboard/add_product_variant.html', {'product_variant_form': product_variant_form})   


@staff_required
@require_POST
def delete_product_variant(request, uid):
    variant = get_object_or_404(ProductVariant, uid=uid)
    try:
        variant.delete()
    except ProtectedError:
        messages.error(request, "This variant appears in orders, so it cannot be deleted. Set its stock to 0 instead.")
    return redirect('product_management')


@staff_required
def update_product_variant(request, uid):
    variant = get_object_or_404(ProductVariant, uid=uid)
    if request.method == 'POST':
        form = ProductVariantForm(request.POST, instance=variant)
        if form.is_valid():
            form.save()
            return redirect('product_management')
    else:
        form = ProductVariantForm(instance=variant)
    return render(request, 'dashboard/update_product_variant.html', {'product_variant_form': form, 'variant': variant})


@staff_required
def banner_coupon_view(request):
    coupons = Coupons.objects.all()
    banners = Banner.objects.all()
    return render(request,'dashboard/banner_coupon.html' ,{'coupons':coupons ,'banners':banners })


@staff_required
def add_coupon(request):
    if request.method == 'POST':
        coupon_form = CouponForm(request.POST)
        if coupon_form.is_valid():
            coupon_form.save()
            return redirect('banner_coupon')  # Redirect to the variant management page
    else:
        coupon_form = CouponForm()
    return render(request, 'dashboard/add_coupon.html', {'coupon_form': coupon_form})   



@staff_required
def update_coupon(request, uid):
    coupon = get_object_or_404(Coupons, uid=uid)
    if request.method == 'POST':
        coupon_form = CouponForm(request.POST, instance=coupon)
        if coupon_form.is_valid():
            coupon_form.save()
            return redirect('banner_coupon')
    else:
        coupon_form = CouponForm(instance=coupon)
    
    return render(request, 'dashboard/update_coupon.html', {'coupon_form': coupon_form, 'coupon': coupon})



@staff_required
@require_POST
def delete_coupon(request, uid):
    coupon = get_object_or_404(Coupons, uid=uid)
    coupon.delete()
    return redirect('banner_coupon')


@staff_required
def add_banner(request):
    if request.method == 'POST':
        banner_form = BannerForms(request.POST,request.FILES)
        if banner_form.is_valid():
            banner_form.save()
            return redirect('banner_coupon')  # Redirect to the variant management page
    else:
        banner_form = BannerForms()

    return render(request, 'dashboard/add_banner.html', {'banner_form': banner_form}) 


@staff_required
def update_banner(request, uid):
    banner = get_object_or_404(Banner, uid=uid)
    if request.method == 'POST':
        banner_form = BannerForms(request.POST, request.FILES, instance=banner)
        if banner_form.is_valid():
            banner_form.save()
            return redirect('banner_coupon')
    else:
        banner_form = BannerForms(instance=banner)
    
    return render(request, 'dashboard/update_banner.html', {'banner_form': banner_form, 'banner': banner})


@staff_required
@require_POST
def delete_banner(request, uid):
    banner = get_object_or_404(Banner, uid=uid)
    banner.delete()
    return redirect('banner_coupon')



@staff_required
def order_management_view(request):
    if request.method == 'POST':
        order_uid = request.POST.get('order_uid')
        order_status = request.POST.get('order_status','processing')
        payment_status = request.POST.get('payment_status','pending')

        # Only accept values that exist in the model's choices.
        valid_order_statuses = {value for value, _ in Order._meta.get_field('order_status').choices}
        valid_payment_statuses = {value for value, _ in Order._meta.get_field('payment_status').choices}
        if order_status not in valid_order_statuses or payment_status not in valid_payment_statuses:
            messages.error(request, "Invalid order or payment status.")
            return redirect('order_management')

        try:
            order = Order.objects.get(uid=order_uid)
            order.order_status = order_status
            order.payment_status = payment_status
            order.save()
            messages.success(request, "Order updated successfully!")
        except Order.DoesNotExist:
            messages.error(request, "Order not found!")

    orders = Order.objects.select_related('user').order_by('-created_at')
    return render(request, 'dashboard/order_management.html', {'orders': orders})


@staff_required
@require_POST
def approve_return(request, order_uid):
    order = get_object_or_404(Order, uid=order_uid)

    if order.return_status == 'requested':
        try:
            with transaction.atomic():
                # Refund logic only if payment was completed
                if order.payment_status == 'paid':
                    user_wallet, _ = Wallet.objects.get_or_create(user=order.user, defaults={'balance': 0})
                    user_wallet.balance += order.final_amount  # Refund the total amount
                    user_wallet.save()

                    # Update the payment status to refunded
                    order.payment_status = 'refunded'

                # Update order statuses
                order.return_status = 'approved'
                order.order_status = 'returned'
                order.save()

                messages.success(request, "Return approved, and wallet refunded if applicable.")
        except Exception:
            logger.exception('Approving return for order %s failed', order.uid)
            messages.error(request, "An error occurred while approving the return.")
    else:
        messages.error(request, "Return request cannot be approved in the current state.")

    return redirect('order_management')

@staff_required
@require_POST
def reject_return(request, order_uid):
    order = get_object_or_404(Order, uid=order_uid)

    if order.return_status == 'requested':
        order.return_status = 'rejected'
        order.save()
        messages.success(request, "Return request rejected.")
    else:
        messages.error(request, "No valid return request found for this order.")

    return redirect('order_management')