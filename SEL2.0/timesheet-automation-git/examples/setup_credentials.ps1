param(
    [Parameter(Mandatory=$true)][string]$Username,
    [Parameter(Mandatory=$true)][string]$Password,
    [string]$UserTarget = 'TimesheetUsername',
    [string]$PassTarget = 'TimesheetPassword'
)

# Requires: PowerShell 5+ and CredentialManager module (Install-Module -Name CredentialManager -Scope CurrentUser -Force)

function Ensure-CredentialManagerModule {
    if (-not (Get-Module -ListAvailable -Name CredentialManager)) {
        Write-Host 'Installing CredentialManager module...'
        Install-Module -Name CredentialManager -Scope CurrentUser -Force -Confirm:$false
    }
}

Ensure-CredentialManagerModule
Import-Module CredentialManager

# Store username (as generic credential with empty password)
New-StoredCredential -Target $UserTarget -UserName $Username -Password '' -Persist LocalMachine | Out-Null

# Store password
New-StoredCredential -Target $PassTarget -UserName $Username -Password $Password -Persist LocalMachine | Out-Null

Write-Host "Stored credentials:`n - Username target: $UserTarget`n - Password target: $PassTarget"



