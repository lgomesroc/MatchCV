import { CommonModule } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { finalize } from 'rxjs';

import { AuthService } from '../../core/services/auth.service';

@Component({
  selector: 'app-delete-account',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './delete-account.html',
  styleUrl: './delete-account.scss',
})
export class DeleteAccountComponent {
  private readonly authService = inject(AuthService);
  private readonly router = inject(Router);

  currentPassword = '';
  confirmation = '';
  errorMessage = '';
  isSubmitting = false;

  submit(): void {
    this.errorMessage = '';
    if (this.confirmation !== 'EXCLUIR MINHA CONTA') {
      this.errorMessage = 'Digite exatamente EXCLUIR MINHA CONTA para confirmar.';
      return;
    }
    if (!this.currentPassword || this.isSubmitting) {
      this.errorMessage = 'Informe sua senha atual.';
      return;
    }

    this.isSubmitting = true;
    this.authService
      .deleteAccount(this.currentPassword, this.confirmation)
      .pipe(finalize(() => (this.isSubmitting = false)))
      .subscribe({
        next: () => {
          this.authService.logout();
          void this.router.navigate(['/login'], {
            state: { accountDeleted: true },
          });
        },
        error: (error: unknown) => {
          if (error instanceof HttpErrorResponse) {
            const detail = error.error?.detail;
            if (typeof detail === 'string' && detail.trim()) {
              this.errorMessage = detail;
              return;
            }
            if (error.status === 401) {
              this.errorMessage = 'Sua sessão expirou. Entre novamente.';
              return;
            }
          }
          this.errorMessage = 'Não foi possível excluir a conta. Tente novamente.';
        },
      });
  }
}
