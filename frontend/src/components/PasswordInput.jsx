import React, { useState } from 'react';
import { Eye, EyeOff, Check, X, ShieldAlert, ShieldCheck } from 'lucide-react';

const SPECIAL_CHARS_REGEX = /[@$!%*?&_+\-=\[\]{};:'",.<>?/\\]/;

export function checkPasswordCriteria(password) {
  const pwd = password || '';
  const lengthValid = pwd.length >= 8;
  const uppercaseValid = /[A-Z]/.test(pwd);
  const lowercaseValid = /[a-z]/.test(pwd);
  const numberValid = /\d/.test(pwd);
  const specialValid = SPECIAL_CHARS_REGEX.test(pwd);

  const criteriaMet = [lengthValid, uppercaseValid, lowercaseValid, numberValid, specialValid].filter(Boolean).length;
  
  let strength = 'Weak';
  if (criteriaMet === 5) {
    strength = 'Strong';
  } else if (criteriaMet >= 3) {
    strength = 'Medium';
  }

  const isValid = criteriaMet === 5;

  return {
    lengthValid,
    uppercaseValid,
    lowercaseValid,
    numberValid,
    specialValid,
    criteriaMet,
    strength,
    isValid
  };
}

export default function PasswordInput({
  password,
  setPassword,
  confirmPassword,
  setConfirmPassword,
  showConfirm = false,
  label = "Password",
  placeholder = "Enter strong password",
  required = true,
  className = ""
}) {
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const {
    lengthValid,
    uppercaseValid,
    lowercaseValid,
    numberValid,
    specialValid,
    criteriaMet,
    strength,
    isValid
  } = checkPasswordCriteria(password);

  const confirmMatch = !showConfirm || (confirmPassword !== undefined && confirmPassword === password && confirmPassword.length > 0);

  return (
    <div className={`space-y-3 ${className}`}>
      {/* Password Field */}
      <div>
        <label className="block text-slate-300 text-xs font-mono uppercase tracking-wider mb-1.5 font-semibold">
          {label} {required && <span className="text-rose-400">*</span>}
        </label>
        <div className="relative">
          <input
            type={showPassword ? 'text' : 'password'}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder={placeholder}
            required={required}
            className="w-full bg-dark-bg/90 border border-dark-border rounded-xl px-3.5 py-2.5 pr-10 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-teal transition-all font-mono"
          />
          <button
            type="button"
            onClick={() => setShowPassword(!showPassword)}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white transition-colors cursor-pointer"
            title={showPassword ? 'Hide password' : 'Show password'}
          >
            {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Password Strength Indicator */}
      {password.length > 0 && (
        <div className="space-y-1.5 p-3 rounded-xl bg-dark-bg/60 border border-dark-border/60">
          <div className="flex items-center justify-between text-[11px] font-mono">
            <span className="text-slate-400">Password Strength:</span>
            <span className={`font-bold uppercase tracking-wider ${
              strength === 'Strong' ? 'text-emerald-400' :
              strength === 'Medium' ? 'text-amber-400' : 'text-rose-400'
            }`}>
              {strength}
            </span>
          </div>

          <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
            <div
              className={`h-full transition-all duration-300 ${
                strength === 'Strong' ? 'bg-emerald-500 w-full' :
                strength === 'Medium' ? 'bg-amber-400 w-3/5' : 'bg-rose-500 w-1/5'
              }`}
            />
          </div>

          {/* Requirements Live Checklist */}
          <div className="pt-2 border-t border-dark-border/40 space-y-1 text-[11px] font-mono">
            <p className="text-slate-400 font-sans text-[10px] mb-1">Password must contain:</p>

            <div className={`flex items-center gap-1.5 ${lengthValid ? 'text-emerald-400' : 'text-slate-400'}`}>
              {lengthValid ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <X className="w-3.5 h-3.5 text-slate-500" />}
              <span>At least 8 characters</span>
            </div>

            <div className={`flex items-center gap-1.5 ${uppercaseValid ? 'text-emerald-400' : 'text-slate-400'}`}>
              {uppercaseValid ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <X className="w-3.5 h-3.5 text-slate-500" />}
              <span>One uppercase letter (A-Z)</span>
            </div>

            <div className={`flex items-center gap-1.5 ${lowercaseValid ? 'text-emerald-400' : 'text-slate-400'}`}>
              {lowercaseValid ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <X className="w-3.5 h-3.5 text-slate-500" />}
              <span>One lowercase letter (a-z)</span>
            </div>

            <div className={`flex items-center gap-1.5 ${numberValid ? 'text-emerald-400' : 'text-slate-400'}`}>
              {numberValid ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <X className="w-3.5 h-3.5 text-slate-500" />}
              <span>One number (0-9)</span>
            </div>

            <div className={`flex items-center gap-1.5 ${specialValid ? 'text-emerald-400' : 'text-slate-400'}`}>
              {specialValid ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <X className="w-3.5 h-3.5 text-slate-500" />}
              <span>One special character (!@#$%^&*)</span>
            </div>
          </div>
        </div>
      )}

      {/* Confirm Password Field */}
      {showConfirm && setConfirmPassword && (
        <div>
          <label className="block text-slate-300 text-xs font-mono uppercase tracking-wider mb-1.5 font-semibold">
            Confirm Password {required && <span className="text-rose-400">*</span>}
          </label>
          <div className="relative">
            <input
              type={showConfirmPassword ? 'text' : 'password'}
              value={confirmPassword || ''}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter password"
              required={required}
              className="w-full bg-dark-bg/90 border border-dark-border rounded-xl px-3.5 py-2.5 pr-10 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-brand-teal transition-all font-mono"
            />
            <button
              type="button"
              onClick={() => setShowConfirmPassword(!showConfirmPassword)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white transition-colors cursor-pointer"
            >
              {showConfirmPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
          </div>

          {confirmPassword && confirmPassword.length > 0 && (
            <div className="mt-1.5 text-[11px] font-mono flex items-center gap-1.5">
              {confirmMatch ? (
                <span className="text-emerald-400 flex items-center gap-1">
                  <Check className="w-3.5 h-3.5" /> Passwords match
                </span>
              ) : (
                <span className="text-rose-400 flex items-center gap-1">
                  <X className="w-3.5 h-3.5" /> Passwords do not match
                </span>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
