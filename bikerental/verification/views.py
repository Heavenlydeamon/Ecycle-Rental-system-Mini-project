from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from .utils import validate_aadhaar_verhoeff, generate_otp
from .models import FakeAadhaar
from home.models import CustomUser


@login_required
def aadhar_verify_view(request):
    instant = request.GET.get('instant') == 'True'
    if request.method == "POST":
        if 'aadhar_number' in request.POST:
            aadhar = request.POST.get("aadhar_number")
            if len(aadhar) != 12 or not aadhar.isdigit():
                messages.error(request, "Aadhaar number must be exactly 12 digits.")
                return render(request, "aadhar_verify.html", {"instant": instant})
            if not FakeAadhaar.objects.filter(number=aadhar).exists():
                messages.error(request, "Invalid Aadhaar number. Please check and try again.")
                return render(request, "aadhar_verify.html", {"instant": instant})
            # Check if Aadhaar is already verified by another user
            if CustomUser.objects.filter(aadhar_number=aadhar, aadhar_verified=True).exclude(id=request.user.id).exists():
                messages.error(request, "Aadhaar number already verified by another user.")
                return render(request, "aadhar_verify.html", {"instant": instant})
            # Generate demo OTP
            otp = generate_otp()
            cache.set(f"otp_{request.user.id}", {'otp': otp, 'aadhar': aadhar}, 300)  # 5 min
            request.session['otp_step'] = True
            return render(request, "aadhar_verify.html", {"instant": instant, "otp": otp, "aadhar": aadhar})
        elif 'otp' in request.POST:
            entered_otp = request.POST.get("otp")
            stored = cache.get(f"otp_{request.user.id}")
            if not stored:
                messages.error(request, "OTP expired or invalid. Please start over.")
                request.session.pop('otp_step', None)
                return render(request, "aadhar_verify.html", {"instant": instant})
            if entered_otp != stored['otp']:
                messages.error(request, "Invalid OTP. Please try again.")
                return render(request, "aadhar_verify.html", {"instant": instant, "otp": stored['otp'], "aadhar": stored['aadhar']})
            # Success
            request.user.aadhar_number = stored['aadhar']
            request.user.aadhar_verified = True
            request.user.save()
            # Store the verified Aadhaar in FakeAadhaar model
            FakeAadhaar.objects.get_or_create(number=stored['aadhar'])
            cache.delete(f"otp_{request.user.id}")
            request.session.pop('otp_step', None)
            messages.success(request, "Aadhaar verified successfully!")
            return redirect("payment" if instant else "user_home")
    return render(request, "aadhar_verify.html", {"instant": instant})
